"""app.py — AnnaSeed：安娜档案半自动做种壳（纯本地）。

用法：
    python app.py            # 启动并打开控制台页面
    python app.py --no-browser
    python app.py --port 8765
    python app.py --data-dir D:\\AnnaSeed
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import threading
import time
import webbrowser
from collections import deque
from pathlib import Path

import i18n
import netcheck
import tray as tray_mod
from engine import TorrentEngine
from selector import DataStore, danger_labels, recommend, scope_labels, strategy_labels

_DANGER_RANK = {"dead": 0, "critical": 1, "endangered": 2, "healthy": 3}

VERSION = "0.4.0"
APP_NAME = "AnnaSeed"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
IS_WINDOWS = os.name == "nt"
IS_MAC = sys.platform == "darwin"
LAUNCH_AGENT_LABEL = "com.annaseed.launcher"

DL_STATES = ("downloading_metadata", "checking_files", "checking_resume_data",
             "queued_for_checking", "allocating", "downloading", "finished")


def default_data_dir():
    """各平台默认数据目录：macOS 用 Application Support，Windows 用 LOCALAPPDATA，其余用 XDG。"""
    if IS_MAC:
        return os.path.join(str(Path.home()), "Library", "Application Support", APP_NAME)
    if IS_WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return os.path.join(base, APP_NAME)
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(str(Path.home()), ".local", "share")
    return os.path.join(base, APP_NAME)


def _atomic_write(path, data: bytes):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _write_json(path, obj):
    _atomic_write(path, json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8"))


def _read_json(path, default):
    try:
        with open(path, "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _clamp(v, lo, hi, default):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


DEFAULTS = {
    "consent": False,
    "lang": "auto",            # auto / zh / en / ru；auto 按系统语言（非中文/俄语 → 英文）
    "save_path": os.path.join(str(Path.home()), "Downloads", "AnnaSeed"),
    "budget_gb": 50.0,
    "strategy": "mixed-rescue",
    "scope": "critical",
    "upload_limit_kb": 1024,   # 0 = 不限
    "download_limit_kb": 0,    # 0 = 不限
    "max_downloads": 2,
    "listen_port": 6881,
    "metadata_timeout_min": 20,
    "skip_metadata": True,
    "max_items": 800,
    # PeerBanHelper（PBH）通过 qBittorrent WebUI API 连接下载器；AnnaSeed 内嵌 libtorrent，
    # 所以单独开一个兼容端口（默认仅本机；Docker 里的 PBH 要再勾选「允许局域网访问」）
    "pbh_enabled": True,
    "pbh_port": 18080,
    "pbh_lan": False,
    "pbh_user": "annaseed",
    "pbh_pass": "annaseed",
}


# ------------------------------------------------------------------ single instance
_mutex_handle = None
_lock_fd = None


def _mutex_name(data_dir):
    h = hashlib.md5(os.path.abspath(data_dir).lower().encode("utf-8")).hexdigest()[:12]
    return "Local\\AnnaSeed-%s" % h


def _acquire_windows_mutex(data_dir):
    global _mutex_handle
    try:
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = ctypes.c_void_p
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        h = k32.CreateMutexW(None, False, _mutex_name(data_dir))
        if not h:
            return True
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            return False
        _mutex_handle = h
        return True
    except Exception:  # noqa: BLE001
        return True


def _acquire_file_lock(data_dir):
    """POSIX（macOS / Linux）：对数据目录下的 annaseed.lock 加 flock 独占非阻塞锁。

    锁随文件描述符存活，进程退出（含崩溃）时内核自动释放，不会留下「僵尸锁」。
    """
    global _lock_fd
    try:
        import fcntl
        os.makedirs(data_dir, exist_ok=True)
        fd = os.open(os.path.join(data_dir, "annaseed.lock"), os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        try:
            os.ftruncate(fd, 0)
            os.write(fd, str(os.getpid()).encode("ascii"))
        except OSError:
            pass
        _lock_fd = fd
        return True
    except Exception:  # noqa: BLE001
        return True


def acquire_single_instance(data_dir):
    """拿单实例锁。返回 True = 本进程是唯一实例；False = 已经有一个实例在跑。"""
    if IS_WINDOWS:
        return _acquire_windows_mutex(data_dir)
    return _acquire_file_lock(data_dir)


def runtime_path(data_dir):
    return os.path.join(data_dir, "runtime.json")


def write_runtime(data_dir, url, port):
    try:
        _write_json(runtime_path(data_dir), {"url": url, "port": port, "pid": os.getpid(), "started": time.time()})
    except OSError:
        pass


def read_runtime(data_dir):
    d = _read_json(runtime_path(data_dir), None)
    if isinstance(d, dict) and d.get("url"):
        return d
    return None


def clear_runtime(data_dir):
    try:
        os.remove(runtime_path(data_dir))
    except OSError:
        pass


# --------------------------------------------------------------------- autostart
def autostart_argv():
    """开机自启要执行的命令行（参数列表，不经过 shell）。"""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--autostart"]
    return [sys.executable, os.path.abspath(sys.argv[0]), "--autostart"]


def autostart_command():
    """Windows Run 键用的命令行字符串（每个参数都带引号）。"""
    return " ".join('"%s"' % a for a in autostart_argv())


def _mac_plist_path():
    return os.path.join(str(Path.home()), "Library", "LaunchAgents", LAUNCH_AGENT_LABEL + ".plist")


def _mac_plist_bytes():
    """macOS LaunchAgent plist：登录时由 launchd 拉起一次，带 --autostart（不弹浏览器）。"""
    import plistlib
    return plistlib.dumps({
        "Label": LAUNCH_AGENT_LABEL,
        "ProgramArguments": autostart_argv(),
        "RunAtLoad": True,
        "LimitLoadToSessionType": "Aqua",
    }, fmt=plistlib.FMT_XML, sort_keys=False)


def autostart_enabled():
    if IS_MAC:
        return os.path.exists(_mac_plist_path())
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as k:
            v, _ = winreg.QueryValueEx(k, APP_NAME)
            return bool(v)
    except OSError:
        return False


def _set_autostart_mac(enable):
    """写 / 删 ~/Library/LaunchAgents/<label>.plist，下次登录生效。

    故意不调用 launchctl bootstrap / bootout：bootout 会把正在运行的同一个 job 一起杀掉，
    而用户常常正是在「本次由自启拉起来」的实例里关闭自启。launchd 每次登录都会扫描
    ~/Library/LaunchAgents，所以写文件 / 删文件就是标准做法。
    """
    path = _mac_plist_path()
    try:
        if enable:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            _atomic_write(path, _mac_plist_bytes())
            return True
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return True
    except OSError:
        return False


def set_autostart(enable):
    if IS_MAC:
        return _set_autostart_mac(enable)
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enable:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


# ------------------------------------------------------------------------- App
class App:
    def __init__(self, data_dir=None, listen_port=None):
        self.data_dir = os.path.abspath(data_dir or default_data_dir())
        self.cache_dir = os.path.join(self.data_dir, "cache")
        self.resume_dir = os.path.join(self.data_dir, "resume")
        for d in (self.data_dir, self.cache_dir, self.resume_dir):
            os.makedirs(d, exist_ok=True)
        self.settings_path = os.path.join(self.data_dir, "settings.json")
        self.state_path = os.path.join(self.data_dir, "state.json")

        self.lock = threading.RLock()
        self.logs = deque(maxlen=200)
        self.stop_event = threading.Event()

        self.settings = dict(DEFAULTS)
        loaded = _read_json(self.settings_path, {})
        if isinstance(loaded, dict):
            self.settings.update({k: v for k, v in loaded.items() if k in DEFAULTS})
        self._sanitize_settings(self.settings)
        self.version = VERSION
        self.lang = i18n.resolve_lang(self.settings.get("lang"))

        self.state = {"torrents": {}}
        st = _read_json(self.state_path, {})
        if isinstance(st, dict) and isinstance(st.get("torrents"), dict):
            self.state["torrents"] = st["torrents"]
        # 上次处于 active 的，全部回到 pending，由调度器按并发数重新拉起
        for rec in self.state["torrents"].values():
            if rec.get("phase") == "active":
                rec["phase"] = "pending"
                rec["activated_at"] = 0.0

        self.data = DataStore(self.cache_dir, lang=self.lang)
        # DataStore.__init__ already loads cache or the bundled baseline.
        # Loading again here used to overwrite the baseline's usable status
        # with a misleading "cache missing" error on a fresh installation.

        port = int(listen_port or self.settings["listen_port"])
        self.engine = TorrentEngine(
            port=port,
            upload_bps=int(self.settings["upload_limit_kb"]) * 1024,
            download_bps=int(self.settings["download_limit_kb"]) * 1024,
            log=self.log,
            lang=self.lang,
        )
        self.engine.resume_cb = self._on_resume

        self._last_status = {}
        self._last_state_save = 0.0
        self._last_resume_req = 0.0
        self._last_stale_check = 0.0
        self._refresh_lock = threading.Lock()
        self._refreshing = False
        self._refresh_thread = None
        self.tray_icon = None
        self._pbh_server = None
        self._pbh_running = None       # (port, bind)，用于检测配置变化
        self._pbh_error = ""
        self._qb_rid = 0
        self.log(self.tr("app.log.started", version=VERSION, dir=self.data_dir))
        self.on_data_loaded()

    # ------------------------------------------------------------------ log
    def tr(self, key, **kw):
        """按当前界面语言取文案。"""
        return i18n.t(self.lang, key, **kw)

    def log(self, msg):
        line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
        self.logs.append(line)
        try:
            print(line, flush=True)
        except Exception:  # noqa: BLE001
            pass

    def set_lang(self, setting):
        """切换语言（设置项 lang → 实际语言），并同步到数据层与引擎。"""
        new_lang = i18n.resolve_lang(setting)
        changed = new_lang != self.lang
        self.lang = new_lang
        self.data.set_lang(new_lang)
        self.engine.lang = new_lang
        return changed

    # ------------------------------------------------------------- settings
    def _sanitize_settings(self, s):
        s["budget_gb"] = _clamp(s.get("budget_gb"), 1, 100000, DEFAULTS["budget_gb"])
        s["upload_limit_kb"] = int(_clamp(s.get("upload_limit_kb"), 0, 10000000, DEFAULTS["upload_limit_kb"]))
        s["download_limit_kb"] = int(_clamp(s.get("download_limit_kb"), 0, 10000000, DEFAULTS["download_limit_kb"]))
        s["max_downloads"] = int(_clamp(s.get("max_downloads"), 1, 50, DEFAULTS["max_downloads"]))
        s["metadata_timeout_min"] = int(_clamp(s.get("metadata_timeout_min"), 1, 1440, DEFAULTS["metadata_timeout_min"]))
        s["listen_port"] = int(_clamp(s.get("listen_port"), 1, 65535, DEFAULTS["listen_port"]))
        s["max_items"] = int(_clamp(s.get("max_items"), 1, 2000, DEFAULTS["max_items"]))
        if s.get("strategy") not in strategy_labels("zh"):
            s["strategy"] = DEFAULTS["strategy"]
        if s.get("scope") not in scope_labels("zh"):
            s["scope"] = DEFAULTS["scope"]
        s["lang"] = i18n.normalize_lang(s.get("lang")) or "auto"
        sp = str(s.get("save_path") or "").strip()
        s["save_path"] = os.path.abspath(sp) if sp else DEFAULTS["save_path"]
        s["skip_metadata"] = bool(s.get("skip_metadata", True))
        s["consent"] = bool(s.get("consent", False))
        s["pbh_enabled"] = bool(s.get("pbh_enabled", DEFAULTS["pbh_enabled"]))
        s["pbh_port"] = int(_clamp(s.get("pbh_port"), 1, 65535, DEFAULTS["pbh_port"]))
        s["pbh_lan"] = bool(s.get("pbh_lan", False))
        s["pbh_user"] = str(s.get("pbh_user") or DEFAULTS["pbh_user"])
        s["pbh_pass"] = str(s.get("pbh_pass") or DEFAULTS["pbh_pass"])
        return s

    def update_settings(self, patch):
        with self.lock:
            p = dict(patch or {})
            autostart = p.pop("autostart", None)
            port_before = self.settings["listen_port"]
            pbh_before = (self.settings["pbh_enabled"], self.settings["pbh_port"],
                          self.settings["pbh_lan"], self.settings["pbh_user"], self.settings["pbh_pass"])
            merged = dict(self.settings)
            merged.update({k: v for k, v in p.items() if k in DEFAULTS})
            self._sanitize_settings(merged)
            self.settings = merged
            _write_json(self.settings_path, self.settings)
            res = {"ok": True}
            if self.set_lang(self.settings.get("lang")):
                res["lang_changed"] = True
            self.engine.apply_limits(
                int(self.settings["upload_limit_kb"]) * 1024,
                int(self.settings["download_limit_kb"]) * 1024,
            )
            if autostart is not None:
                res["autostart"] = set_autostart(bool(autostart))
            if self.settings["listen_port"] != port_before:
                res["note"] = self.tr("app.note.port_restart")
            pbh_after = (self.settings["pbh_enabled"], self.settings["pbh_port"],
                         self.settings["pbh_lan"], self.settings["pbh_user"], self.settings["pbh_pass"])
            if pbh_after != pbh_before:
                self.reconfigure_pbh()
            self.log(self.tr(
                "app.log.settings_saved",
                budget="%.0f" % self.settings["budget_gb"],
                strategy=strategy_labels(self.lang).get(self.settings["strategy"], ""),
                upload=self.settings["upload_limit_kb"] or self.tr("app.unlimited"),
            ))
            return res

    # ------------------------------------ qBittorrent 兼容接口（PeerBanHelper）
    def qb_rid(self):
        self._qb_rid += 1
        return self._qb_rid

    def pbh_status(self):
        with self.lock:
            return {
                "enabled": bool(self.settings["pbh_enabled"]),
                "running": self._pbh_server is not None,
                "port": int(self.settings["pbh_port"]),
                "lan": bool(self.settings["pbh_lan"]),
                "url": "http://%s:%d" % (
                    self.tr("app.pbh.this_ip") if self.settings["pbh_lan"] else "127.0.0.1",
                    self.settings["pbh_port"]),
                "error": self._pbh_error,
                "user": self.settings["pbh_user"],
            }

    def reconfigure_pbh(self):
        """按设置启动/停止 qBittorrent 兼容 API 服务（给 PBH 连）。"""
        import qbapi
        with self.lock:
            enabled = bool(self.settings["pbh_enabled"])
            port = int(self.settings["pbh_port"])
            lan = bool(self.settings["pbh_lan"])
        endpoint = (port, "0.0.0.0" if lan else "127.0.0.1")
        if self._pbh_running == endpoint and self._pbh_server is not None:
            return
        old, self._pbh_server = self._pbh_server, None
        self._pbh_running = None
        if old is not None:
            try:
                old.shutdown()
                old.server_close()
            except Exception:  # noqa: BLE001
                pass
        if not enabled:
            self._pbh_error = ""
            return
        try:
            self._pbh_server = qbapi.start_server(self, port, endpoint[1])
            self._pbh_running = endpoint
            self._pbh_error = ""
            self.log(self.tr("app.log.pbh_listening",
                             url="http://%s:%d" % (endpoint[1], port),
                             user=self.settings["pbh_user"], pwd=self.settings["pbh_pass"]))
        except Exception as e:  # noqa: BLE001
            self._pbh_server = None
            self._pbh_error = str(e)
            self.log(self.tr("app.log.pbh_failed", error=self._pbh_error))

    def apply_qb_preferences(self, prefs):
        """PBH 的 /app/setPreferences：应用封禁表、全局限速、监听端口。"""
        with self.lock:
            changed = False
            if isinstance(prefs.get("banned_IPs"), str):
                banned = [x.strip() for x in prefs["banned_IPs"].splitlines() if x.strip()]
                self.engine.set_ip_bans(banned)
            for src, dst in (("up_limit", "upload_limit_kb"), ("dl_limit", "download_limit_kb")):
                if src in prefs:
                    try:
                        kb = max(0, int(int(prefs[src]) // 1024))
                    except Exception:  # noqa: BLE001
                        kb = 0
                    if int(self.settings[dst]) != kb:
                        self.settings[dst] = kb
                        changed = True
            if "listen_port" in prefs:
                try:
                    p = int(prefs["listen_port"])
                except Exception:  # noqa: BLE001
                    p = 0
                if 0 < p < 65536 and int(self.settings["listen_port"]) != p:
                    if self.engine.set_listen_port(p):
                        self.settings["listen_port"] = p
                        changed = True
            if changed:
                _write_json(os.path.join(self.data_dir, "settings.json"), self.settings)
                self.engine.apply_limits(self.settings)
                self.log(self.tr("app.log.pbh_applied"))

    def qb_ban_peers(self, ips):
        return self.engine.add_ip_bans(ips)

    # ---------------------------------------------------------------- budget
    def used_gb(self):
        total = 0.0
        for rec in self.state["torrents"].values():
            if rec.get("phase") in ("active", "pending"):
                total += float(rec.get("size") or 0)
        return total

    def remaining_gb(self):
        return max(0.0, float(self.settings["budget_gb"]) - self.used_gb())

    # ------------------------------------------------------------ recommend
    def _row_by_btih(self, btih):
        for r in self.data.rows:
            if r["btih"] == btih:
                return r
        return None

    def recommend_payload(self):
        with self.lock:
            if not self.data.meta.get("ok") or not self.data.rows:
                return {"ok": False, "error": self.tr("app.err.no_data")}
            rem = self.remaining_gb()
            if rem <= 0.05:
                return {"ok": False, "error": self.tr(
                    "app.err.budget_used",
                    budget="%.0f" % float(self.settings["budget_gb"]),
                    used="%.1f" % self.used_gb())}
            exclude = set(self.state["torrents"].keys())
            picked, used = recommend(
                self.data.rows, rem,
                strategy=self.settings["strategy"],
                scope=self.settings["scope"],
                exclude=exclude,
                skip_metadata=bool(self.settings["skip_metadata"]),
                max_items=int(self.settings["max_items"]),
            )
            items = [{
                "btih": r["btih"], "name": r["name"], "size": round(r["size"], 3),
                "danger": r["danger"], "seeders": r["seeders"], "leechers": r["leechers"],
                "anna": r["anna"], "trend": r["trend"], "aa": r["aa"],
                "group": r["group"], "source": r["source"],
            } for r in picked]
            return {
                "ok": True,
                "items": items,
                "count": len(items),
                "used_gb": round(used, 2),
                "budget_gb": round(rem, 2),
                "total_gb": round(rem, 2),
                "strategy": self.settings["strategy"],
                "scope": self.settings["scope"],
            }

    # ---------------------------------------------------------------- start
    def start_btihs(self, btihs):
        btihs = [str(b).lower().strip() for b in (btihs or []) if str(b).strip()]
        with self.lock:
            if not self.settings.get("consent"):
                return {"ok": False, "error": self.tr("app.err.consent")}
            if not btihs:
                return {"ok": False, "error": self.tr("app.err.no_selection")}
            rows = {r["btih"]: r for r in self.data.rows}
            new = []
            skipped = 0
            for b in btihs:
                if b in self.state["torrents"]:
                    skipped += 1
                    continue
                r = rows.get(b)
                if not r or not r["magnet"]:
                    skipped += 1
                    continue
                new.append(r)
            if not new:
                return {"ok": False, "error": self.tr("app.err.none_new")}
            add_gb = sum(r["size"] for r in new)
            if self.used_gb() + add_gb > float(self.settings["budget_gb"]) + 0.01:
                return {"ok": False, "error": self.tr(
                    "app.err.over_budget", need="%.2f" % add_gb, left="%.2f" % self.remaining_gb())}
            now = time.time()
            for r in new:
                self.state["torrents"][r["btih"]] = {
                    "btih": r["btih"], "name": r["name"], "size": r["size"],
                    "danger": r["danger"], "group": r["group"], "source": r["source"],
                    "aa": r["aa"], "magnet": r["magnet"],
                    "save_path": self.settings["save_path"],
                    "phase": "pending", "added_at": now, "activated_at": 0.0, "reason": "",
                    # 救治统计：加入时的做种者数 → 之后每次数据刷新更新
                    "seeders_at_add": r["seeders"], "seeders_now": r["seeders"],
                    "danger_now": r["danger"], "improved": False, "rescued": False,
                }
            self._save_state()
            self.log(self.tr("app.log.queued", n=len(new), gb="%.2f" % add_gb, skipped=skipped))
            return {"ok": True, "added": len(new), "skipped": skipped, "add_gb": round(add_gb, 2)}

    # --------------------------------------------------------------- remove
    def remove_one(self, btih, delete_data=False):
        btih = str(btih).lower()
        with self.lock:
            rec = self.state["torrents"].get(btih)
            if not rec:
                return {"ok": False, "error": self.tr("app.err.no_task")}
            if rec.get("phase") == "active":
                self.engine.remove(btih, delete_files=bool(delete_data))
            self.state["torrents"].pop(btih, None)
            try:
                rp = os.path.join(self.resume_dir, btih + ".bin")
                if os.path.exists(rp):
                    os.remove(rp)
            except OSError:
                pass
            self._save_state()
            return {"ok": True}

    def remove_all(self, delete_data=False):
        with self.lock:
            for btih in list(self.state["torrents"].keys()):
                self.remove_one(btih, delete_data)
            return {"ok": True}

    def retry(self, btih):
        btih = str(btih).lower()
        with self.lock:
            rec = self.state["torrents"].get(btih)
            if not rec:
                return {"ok": False, "error": self.tr("app.err.no_task")}
            if rec.get("phase") != "failed":
                return {"ok": False, "error": self.tr("app.err.retry_failed")}
            rec["phase"] = "pending"
            rec["activated_at"] = 0.0
            rec["reason"] = ""
            self._save_state()
            return {"ok": True}

    # ------------------------------------------------------------ activate
    def _resume_path(self, btih):
        return os.path.join(self.resume_dir, btih + ".bin")

    def _read_resume(self, btih):
        try:
            with open(self._resume_path(btih), "rb") as f:
                return f.read() or None
        except OSError:
            return None

    def _on_resume(self, btih, blob):
        try:
            _atomic_write(self._resume_path(btih), blob)
        except OSError as e:
            self.log(self.tr("app.log.resume_save_failed", err=e))

    def _activate(self, btih):
        rec = self.state["torrents"][btih]
        try:
            self.engine.add(btih, rec["magnet"], rec["save_path"], resume_blob=self._read_resume(btih))
            rec["phase"] = "active"
            rec["activated_at"] = time.time()
            rec["reason"] = ""
        except Exception as e:  # noqa: BLE001
            rec["phase"] = "failed"
            rec["reason"] = self.tr("app.reason.add_failed", err=e)
            self.log(self.tr("app.log.add_failed", name=rec.get("name", "")[:60], err=e))

    def _fail(self, btih, reason):
        rec = self.state["torrents"].get(btih)
        if not rec:
            return
        self.engine.remove(btih, delete_files=False)
        rec["phase"] = "failed"
        rec["reason"] = reason
        self.log(self.tr("app.log.abandoned", name=rec.get("name", btih)[:60], reason=reason))

    # ------------------------------------------------------------------ tick
    def tick(self):
        now = time.time()
        with self.lock:
            sts = self.engine.poll()
            self._last_status = sts

            # 1) 报错 / 元数据超时
            for btih, st in sts.items():
                rec = self.state["torrents"].get(btih)
                if not rec or rec.get("phase") != "active":
                    continue
                if st["errc"]:
                    self._fail(btih, self.tr("app.reason.engine_error", err=st["errc"]))
                    continue
                if st["state"] == "downloading_metadata" and rec.get("activated_at"):
                    if now - float(rec["activated_at"]) > float(self.settings["metadata_timeout_min"]) * 60:
                        self._fail(btih, self.tr("app.reason.meta_timeout", min=int(self.settings["metadata_timeout_min"])))

            # 2) 并发调度：在下载的任务数 < max_downloads 时，从 pending 里拉起
            maxdl = int(self.settings["max_downloads"])
            active_dl = 0
            for btih, rec in self.state["torrents"].items():
                if rec.get("phase") == "active":
                    st = sts.get(btih)
                    if st and st["state"] in DL_STATES:
                        active_dl += 1
            if active_dl < maxdl:
                for btih, rec in self.state["torrents"].items():
                    if rec.get("phase") != "pending":
                        continue
                    self._activate(btih)
                    if rec.get("phase") == "active":
                        sts = self.engine.poll()
                        self._last_status = sts
                        st = sts.get(btih)
                        if st and st["state"] in DL_STATES:
                            active_dl += 1
                    if active_dl >= maxdl:
                        break

            # 3) 定期请求写 resume（结果在 poll 的 alert 里回来再落盘）
            if now - self._last_resume_req > 60:
                self._last_resume_req = now
                self.engine.save_resume_all()

            # 4) 状态落盘（有变化或每 30 秒）
            if now - self._last_state_save > 30:
                self._save_state()

            # 5) 数据过期检查（每 5 分钟）
            if now - self._last_stale_check > 300:
                self._last_stale_check = now
                if self.data.is_stale() and not self._refreshing:
                    self.start_refresh_bg()

    def _save_state(self):
        try:
            _write_json(self.state_path, self.state)
            self._last_state_save = time.time()
        except OSError as e:
            self.log(self.tr("app.log.state_write_failed", err=e))

    # ------------------------------------------------------- 救治统计（救活/脱离濒危）
    def on_data_loaded(self):
        """每次数据（重新）加载后，对比任务加入时的做种者数，更新“脱离濒危 / 已救活”。"""
        rows = {r["btih"]: r for r in self.data.rows}
        if not rows:
            return
        now = time.time()
        changed = False
        with self.lock:
            for rec in self.state["torrents"].values():
                r = rows.get(rec["btih"])
                if not r:
                    continue
                at_add = rec.get("seeders_at_add")
                if at_add is None:
                    at_add = r["seeders"]
                    rec["seeders_at_add"] = at_add
                rec["seeders_now"] = r["seeders"]
                rec["danger_now"] = r["danger"]
                d0 = rec.get("danger") or ""
                if d0 not in ("critical", "endangered") or r["seeders"] <= at_add:
                    continue
                if not rec.get("improved") and _DANGER_RANK.get(r["danger"], 0) > _DANGER_RANK.get(d0, 0):
                    rec["improved"] = True
                    rec["improved_at"] = now
                    changed = True
                    self.log(self.tr(
                        "app.log.rescued_tier",
                        name=rec.get("name", "")[:50], before=at_add, after=r["seeders"],
                        **{"from": d0, "to": r["danger"]}))
                if r["danger"] == "healthy" and not rec.get("rescued"):
                    rec["rescued"] = True
                    rec["rescued_at"] = now
                    changed = True
                    self.log(self.tr(
                        "app.log.rescued_healthy",
                        name=rec.get("name", "")[:50], before=at_add, after=r["seeders"]))
            if changed:
                self._save_state()

    # ---------------------------------------------------------- 端口可达性自检
    def port_test(self):
        port = self.engine.listen_port()
        res = netcheck.port_test(port, self.engine.external_ip, lang=self.lang)
        res["portmap"] = ("ok" if self.engine.portmap_ok else
                          ("fail" if self.engine.portmap_ok is False else "unknown"))
        res["incoming"] = self.engine.incoming
        res["incoming_10m"] = self.engine.incoming_recent(600)
        if res.get("ok"):
            self.log(self.tr(
                "app.log.port_ok", ip=res["ip"], port=res["port"],
                reachable=res["reachable"], checked=res["checked"],
                extra=(self.tr("app.log.port_ok_extra", err=res.get("error")) if res.get("error") else "")))
        else:
            self.log(self.tr("app.log.port_fail", err=res.get("error")))
        return res

    # ---------------------------------------------------------------- refresh
    def start_refresh_bg(self):
        with self._refresh_lock:
            if self._refreshing:
                return False
            self._refreshing = True

        def work():
            try:
                ok = self.data.refresh()
                if ok:
                    self.log(self.tr(
                        "app.log.data_refreshed",
                        time=self.data.meta.get("scrape_time"), count=self.data.meta.get("count")))
                    self.on_data_loaded()
                else:
                    self.log(self.tr("app.log.data_refresh_failed", err=self.data.meta.get("error")))
            finally:
                with self._refresh_lock:
                    self._refreshing = False

        t = threading.Thread(target=work, name="annaseed-refresh")
        self._refresh_thread = t
        t.start()
        return True

    # --------------------------------------------------------------- snapshot
    def snapshot(self):
        now = time.time()
        with self.lock:
            sts = self._last_status or {}
            torrents = []
            agg = {"active": 0, "seeding": 0, "downloading": 0, "pending": 0, "failed": 0,
                   "uploaded": 0, "download_rate": 0, "upload_rate": 0}
            order = {"active": 0, "pending": 1, "failed": 2}
            recs = sorted(self.state["torrents"].values(),
                          key=lambda r: (order.get(r.get("phase"), 9), r.get("added_at") or 0))
            for rec in recs:
                btih = rec["btih"]
                phase = rec.get("phase", "pending")
                st = sts.get(btih) if phase == "active" else None
                if phase == "active":
                    agg["active"] += 1
                    if st:
                        if st["state"] == "seeding" or st["is_seeding"]:
                            agg["seeding"] += 1
                        elif st["state"] in DL_STATES:
                            agg["downloading"] += 1
                        agg["uploaded"] += st["uploaded"]
                        agg["download_rate"] += st["download_rate"]
                        agg["upload_rate"] += st["upload_rate"]
                elif phase == "pending":
                    agg["pending"] += 1
                elif phase == "failed":
                    agg["failed"] += 1
                torrents.append({
                    "btih": btih,
                    "name": rec.get("name", ""),
                    "size": rec.get("size", 0),
                    "danger": rec.get("danger", ""),
                    "phase": phase,
                    "state": (st or {}).get("state", ""),
                    "state_zh": (self.tr("state.pending") if phase == "pending" else
                                 (self.tr("state.failed") if phase == "failed" else
                                  (st or {}).get("state_zh", "…"))),
                    "progress": (st or {}).get("progress", 0.0),
                    "uploaded": (st or {}).get("uploaded", 0),
                    "download_rate": (st or {}).get("download_rate", 0),
                    "upload_rate": (st or {}).get("upload_rate", 0),
                    "peers": (st or {}).get("peers", 0),
                    "seeds": (st or {}).get("seeds", 0),
                    "reason": rec.get("reason", ""),
                    "save_path": rec.get("save_path", ""),
                    # 救治统计
                    "seeders_at_add": rec.get("seeders_at_add"),
                    "seeders_now": rec.get("seeders_now"),
                    "danger_now": rec.get("danger_now", rec.get("danger")),
                    "improved": bool(rec.get("improved")),
                    "rescued": bool(rec.get("rescued")),
                    "healed_at": rec.get("rescued_at") or rec.get("improved_at") or 0,
                })
            healed = [t for t in torrents if t["rescued"] or t["improved"]]
            healed.sort(key=lambda t: (0 if t["rescued"] else 1, -(t.get("healed_at") or 0)))
            used = self.used_gb()
            budget = float(self.settings["budget_gb"])
            meta = i18n.data_view(self.lang, self.data.meta)
            return {
                "ok": True,
                "version": VERSION,
                "lang": self.lang,
                "lang_setting": self.settings.get("lang", "auto"),
                "settings": dict(self.settings),
                "autostart": autostart_enabled(),
                "strategies": strategy_labels(self.lang),
                "scopes": scope_labels(self.lang),
                "danger_zh": danger_labels(self.lang),
                "data": {
                    "scrape_time": meta.get("scrape_time"),
                    "fetched_at": meta.get("fetched_at"),
                    "count": meta.get("count", 0),
                    "source": meta.get("source", ""),
                    "error": meta.get("error", ""),
                    "warning": meta.get("warning", ""),
                    "stale": bool(meta.get("stale")),
                    "ok": bool(meta.get("ok")),
                    "stats": self.data.stats,
                },
                "refreshing": self._refreshing,
                "summary": {
                    "active": agg["active"], "seeding": agg["seeding"],
                    "downloading": agg["downloading"], "pending": agg["pending"],
                    "failed": agg["failed"], "uploaded": agg["uploaded"],
                    "upload_rate": agg["upload_rate"], "download_rate": agg["download_rate"],
                    "used_gb": round(used, 2), "budget_gb": round(budget, 2),
                    "remaining_gb": round(max(0.0, budget - used), 2),
                    "improved": sum(1 for t in torrents if t["improved"]),
                    "rescued": sum(1 for t in torrents if t["rescued"]),
                    "rescued_gb": round(sum(float(t.get("size") or 0) for t in torrents if t["improved"] or t["rescued"]), 2),
                },
                "torrents": torrents,
                "healed": healed[:100],
                "net": {
                    "listen_port": self.engine.listen_port(),
                    "incoming": self.engine.incoming,
                    "incoming_10m": self.engine.incoming_recent(600),
                    "last_incoming_ago": (int(now - self.engine.last_incoming)
                                          if self.engine.last_incoming else None),
                    "external_ip": self.engine.external_ip,
                    "portmap": ("ok" if self.engine.portmap_ok else
                                ("fail" if self.engine.portmap_ok is False else "unknown")),
                    "portmap_msg": self.engine.portmap_msg,
                    "listen_ok": bool(self.engine.listen_ok),
                    "listen_msg": self.engine.listen_msg,
                },
                "pbh": self.pbh_status(),
                "logs": list(self.logs)[-60:],
            }

    # -------------------------------------------------------------- shutdown
    def shutdown(self):
        self.log(self.tr("app.log.quitting"))
        t = self._refresh_thread
        if t is not None and t.is_alive():
            self.log(self.tr("app.log.wait_refresh"))
            t.join(timeout=15)
        old, self._pbh_server = self._pbh_server, None
        self._pbh_running = None
        if old is not None:
            try:
                old.shutdown()
                old.server_close()
            except Exception:  # noqa: BLE001
                pass
        try:
            self.engine.shutdown()
        except Exception as e:  # noqa: BLE001
            self.log(self.tr("app.log.engine_exit_error", err=e))
        with self.lock:
            self._save_state()
        self.log(self.tr("app.log.exited"))


# ------------------------------------------------------------------------ main
def main(argv=None):
    # 输出到管道/重定向时统一用 UTF-8，保证中/英/俄文在任意终端都不乱码
    for _stream in (sys.stdout, sys.stderr):
        try:
            if _stream is not None and not _stream.isatty():
                _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    cli_lang = i18n.detect_system_lang()

    def ct(key, **kw):
        return i18n.t(cli_lang, key, **kw)

    ap = argparse.ArgumentParser(description=ct("cli.desc"))
    ap.add_argument("--no-browser", action="store_true", help=ct("cli.no_browser"))
    ap.add_argument("--autostart", action="store_true", help=ct("cli.autostart"))
    ap.add_argument("--port", type=int, default=0, help=ct("cli.port"))
    ap.add_argument("--data-dir", default=None, help=ct("cli.data_dir", path=default_data_dir()).replace("%", "%%"))
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(argv)
    if args.version:
        print(VERSION)
        return 0

    data_dir = os.path.abspath(args.data_dir or default_data_dir())

    # 单实例：同一数据目录只允许一个 AnnaSeed 在跑；重复启动就打开已经在跑的那个控制台
    if not acquire_single_instance(data_dir):
        rt = read_runtime(data_dir)
        print(ct("cli.already_running"))
        if rt:
            print(ct("cli.console_url", url=rt["url"]))
            if not (args.no_browser or args.autostart):
                try:
                    webbrowser.open(rt["url"])
                except Exception:  # noqa: BLE001
                    pass
        else:
            print(ct("cli.no_runtime_url"))
        return 0

    app = App(data_dir=data_dir)

    # 后台刷新数据（过期或为空时）
    if app.data.is_stale():
        app.start_refresh_bg()

    from webui import start_server
    server, port = start_server(app, args.port)
    url = "http://127.0.0.1:%d/" % port
    write_runtime(data_dir, url, port)
    app.log(app.tr("app.log.console_url", url=url))
    app.reconfigure_pbh()

    if not (args.no_browser or args.autostart):
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass

    def _loop():
        try:
            while not app.stop_event.is_set():
                app.tick()
                app.stop_event.wait(1.0)
        except KeyboardInterrupt:
            pass

    try:
        if IS_MAC:
            # macOS：pystray 的 NSStatusItem 必须在主线程跑 run()（run_detached 在 macOS 不支持），
            # 所以把 tick 循环放后台线程，主线程留给托盘事件循环。
            worker = threading.Thread(target=_loop, daemon=True, name="annaseed-loop")
            worker.start()
            ran = False
            try:
                ran = tray_mod.run_tray_main(app, url)
            except Exception as e:  # noqa: BLE001
                app.log(app.tr("app.log.tray_exception", err=e))
            if not ran:
                # 托盘不可用：退回「主线程等退出信号」，Ctrl+C / 控制台里的退出按钮都能结束
                try:
                    while not app.stop_event.wait(1.0):
                        pass
                except KeyboardInterrupt:
                    pass
            worker.join(timeout=15)
        else:
            try:
                tray_mod.start_tray(app, url)
            except Exception as e:  # noqa: BLE001
                app.log(app.tr("app.log.tray_exception", err=e))
            _loop()
    finally:
        print("")
        tray_mod.stop_tray(app.tray_icon)
        app.shutdown()
        try:
            server.shutdown()
        except Exception:  # noqa: BLE001
            pass
        clear_runtime(data_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
