"""selector.py — 读取 ATor 的 swarm_triage 数据并选种。

选种逻辑移植自 ATor 仓库 docs/js/dashboard/seed-picker.js（5 种方案），
只是去掉了随机抖动，保证同一份数据 + 同一套设置得到同一份推荐结果。

数据字段（ATor data 分支 swarm_triage.json 精简后）：
  btih, name, group, source, size(GB), meta, seeders, leechers, completed,
  danger, anna, magnet, aa, obsolete, trend
"""
from __future__ import annotations

import gzip
import json
import os
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import i18n

# 国内网络下 raw.githubusercontent / jsdelivr 经常 403 或超时；多源并发，谁先返回有效数据用谁。
DATA_URLS = [
    # 中文镜像站，直接托管 ATor 的完整 swarm_triage.json；放在首位让能访问它的用户优先使用。
    "https://saveanna.org/data/swarm_triage.json",
    "https://raw.githubusercontent.com/Project-ELYX/ATor/data/swarm_triage.json",
    "https://cdn.jsdelivr.net/gh/Project-ELYX/ATor@data/swarm_triage.json",
    "https://fastly.jsdelivr.net/gh/Project-ELYX/ATor@data/swarm_triage.json",
    "https://gcore.jsdelivr.net/gh/Project-ELYX/ATor@data/swarm_triage.json",
    "https://testingcf.jsdelivr.net/gh/Project-ELYX/ATor@data/swarm_triage.json",
    "https://ghproxy.net/https://raw.githubusercontent.com/Project-ELYX/ATor/data/swarm_triage.json",
    "https://ghfast.top/https://raw.githubusercontent.com/Project-ELYX/ATor/data/swarm_triage.json",
    "https://gh-proxy.com/https://raw.githubusercontent.com/Project-ELYX/ATor/data/swarm_triage.json",
    "https://raw.gitmirror.com/Project-ELYX/ATor/data/swarm_triage.json",
    "https://github.moeyy.xyz/https://raw.githubusercontent.com/Project-ELYX/ATor/data/swarm_triage.json",
]


def _baseline_path():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "data", "swarm_triage.baseline.json.gz")


def _fetch_url(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "AnnaSeed/0.3", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        blob = resp.read()
    parsed = json.loads(blob.decode("utf-8"))
    if not isinstance(parsed.get("rows"), list) or len(parsed["rows"]) < 100:
        raise ValueError(i18n.t("zh", "data.err.bad_payload"))
    return blob

DANGER_ORDER = {"dead": 0, "critical": 1, "endangered": 2, "healthy": 3, "unknown": 4}
S_BONUS = {"supply-limited": -2, "stable": 0, "fragment": 5, "gone": 10}  # 数据里目前没有 swarm_state，保留映射
T_BONUS = {"hemorrhaging": -3, "bleeding": -1, "new": 0, "stable": 0, "recovering": 1, "rallying": 3}

STRATEGY_IDS = ("mixed-rescue", "danger-first", "anna-formula", "smallest-first", "biggest-impact")
SCOPE_IDS = ("critical", "need")
DANGER_IDS = ("dead", "critical", "endangered", "healthy", "unknown")


def strategy_labels(lang):
    """选种方案 id → 当前语言的显示文本。"""
    return {k: i18n.t(lang, "strategy." + k) for k in STRATEGY_IDS}


def scope_labels(lang):
    """选种范围 id → 当前语言的显示文本。"""
    return {k: i18n.t(lang, "scope." + k) for k in SCOPE_IDS}


def danger_labels(lang):
    """危险等级 id → 当前语言的显示文本。"""
    return {k: i18n.t(lang, "danger." + k) for k in DANGER_IDS}


# 兼容旧代码：默认中文标签
STRATEGIES = strategy_labels("zh")
SCOPES = scope_labels("zh")
DANGER_ZH = danger_labels("zh")


def _fnum(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _slim(r):
    return {
        "btih": str(r.get("btih") or "").lower(),
        "name": str(r.get("name") or ""),
        "group": str(r.get("group") or ""),
        "source": str(r.get("source") or ""),
        "size": _fnum(r.get("data_size_gb")),
        "meta": bool(r.get("is_metadata")),
        "seeders": int(_fnum(r.get("live_seeders"))),
        "leechers": int(_fnum(r.get("live_leechers"))),
        "completed": int(_fnum(r.get("live_completed"))),
        "danger": str(r.get("danger") or "unknown"),
        "anna": _fnum(r.get("anna_score"), -1.0),
        "magnet": str(r.get("magnet") or ""),
        "aa": bool(r.get("aa_seeding")),
        "obsolete": bool(r.get("obsolete")),
        "trend": str(r.get("trend") or ""),
    }


def _swarm_key(r):
    """做种者越少、下载者越多、趋势越好 → 分越低 → 越优先。与 ATor 的排序键一致。"""
    return (
        r["seeders"]
        + 0.3 * r["leechers"]
        + S_BONUS.get(r.get("swarm_state") or "", 0)
        + T_BONUS.get(r["trend"], 0)
    )


def recommend(rows, budget_gb, strategy="mixed-rescue", scope="critical",
              exclude=None, skip_metadata=True, max_items=800):
    """在 budget_gb 的空间内挑出一批种子。

    返回 (picked, used_gb)；picked 是 row 列表，按挑选顺序。
    死种永远不会被选中：它们没有可用数据源，光加磁力是下不动的。
    """
    exclude = set(exclude or ())
    allowed = {"critical"} if scope == "critical" else {"critical", "endangered"}
    cands = []
    for r in rows:
        if r["obsolete"] or not r["magnet"] or r["size"] <= 0:
            continue
        if r["meta"] and skip_metadata:
            continue
        if r["danger"] not in allowed:
            continue
        if r["btih"] in exclude:
            continue
        if r["size"] > budget_gb:
            continue
        cands.append(r)

    picked = []
    used = 0.0

    if strategy == "mixed-rescue":
        buckets = {k: [] for k in allowed}
        for r in cands:
            buckets[r["danger"]].append(r)
        for k in buckets:
            buckets[k].sort(key=_swarm_key)
        order = [k for k in ("critical", "endangered") if k in allowed]
        idx = {k: 0 for k in order}
        stuck = 0
        while stuck < len(order) and len(picked) < max_items:
            stuck = 0
            for lvl in order:
                b = buckets[lvl]
                added = False
                while idx[lvl] < len(b):
                    r = b[idx[lvl]]
                    idx[lvl] += 1
                    if used + r["size"] <= budget_gb and len(picked) < max_items:
                        picked.append(r)
                        used += r["size"]
                        added = True
                        break
                if not added:
                    stuck += 1
    else:
        if strategy == "danger-first":
            cands.sort(key=lambda r: (DANGER_ORDER.get(r["danger"], 4), _swarm_key(r)))
        elif strategy == "anna-formula":
            cands.sort(key=lambda r: (
                S_BONUS.get(r.get("swarm_state") or "", 0),
                r["anna"] if r["anna"] >= 0 else 1e9,
            ))
        elif strategy == "smallest-first":
            cands.sort(key=lambda r: (S_BONUS.get(r.get("swarm_state") or "", 0), r["size"]))
        elif strategy == "biggest-impact":
            cands.sort(key=lambda r: (
                S_BONUS.get(r.get("swarm_state") or "", 0),
                DANGER_ORDER.get(r["danger"], 4),
                -r["size"],
            ))
        else:
            raise ValueError("unknown strategy: %s" % strategy)
        for r in cands:
            if len(picked) >= max_items:
                break
            if used + r["size"] <= budget_gb:
                picked.append(r)
                used += r["size"]

    return picked, used


class DataStore:
    """swarm_triage.json 的本地缓存 + 下载刷新。"""

    def __init__(self, cache_dir, lang="zh"):
        self.cache_dir = cache_dir
        self.path = os.path.join(cache_dir, "swarm_triage.json")
        self._lock = threading.RLock()
        self.lang = lang if lang in i18n.LANGS else "zh"
        self.rows = []
        self.stats = {}
        self.meta = {"scrape_time": None, "fetched_at": None, "source": "", "count": 0,
                     "ok": False, "error": "", "warning": "", "warning_key": "", "warning_args": {},
                     "stale": True}
        self._refreshing = False
        # 首次运行或缓存损坏时先加载内置基线，保证国内断网也能直接选种；后台再尝试在线刷新。
        if not self.load():
            self.load_baseline()

    # ---------- 语言 ----------
    def set_lang(self, lang):
        """切换语言，并按新语言重新渲染提示文本（不改变数据本身）。"""
        lang = i18n.normalize_lang(lang)
        with self._lock:
            self.lang = lang if lang in i18n.LANGS else "zh"
            key = self.meta.get("warning_key")
            if key:
                self.meta["warning"] = i18n.t(self.lang, key, **self._fmt_args(self.meta.get("warning_args") or {}))

    def _fmt_args(self, args):
        out = dict(args)
        if "source" in out:
            out["source"] = i18n.source_label(self.lang, out["source"])
        return out

    def _warn(self, key, **args):
        """记录提示：保留 key/args（供切换语言后重建）与当前语言的 warning 文本。"""
        self.meta["warning_key"] = key
        self.meta["warning_args"] = dict(args)
        self.meta["warning"] = i18n.t(self.lang, key, **self._fmt_args(args))

    # ---------- 读内置基线 ----------
    def load_baseline(self):
        try:
            with gzip.open(_baseline_path(), "rb") as f:
                raw = json.loads(f.read().decode("utf-8"))
            rows = [_slim(r) for r in raw.get("rows", [])]
            if len(rows) < 100:
                raise ValueError("baseline rows too few: %d" % len(rows))
        except Exception as e:  # noqa: BLE001
            with self._lock:
                self.meta["error"] = i18n.t(self.lang, "data.err.baseline_unavailable", err=e)
                self.meta["ok"] = False
            return False
        st = raw.get("stats", {}) or {}
        with self._lock:
            self.rows = rows
            self.stats = st
            self.meta.update({
                "scrape_time": st.get("scrape_time"),
                "fetched_at": "内置基线",
                "fetched_ts": 0,
                "count": len(rows),
                "ok": True,
                "source": "内置基线",
                "stale": True,
                "error": "",
            })
            self._warn("data.warn.baseline", n=len(rows))
        return True

    # ---------- 读本地缓存 ----------
    def load(self):
        try:
            with open(self.path, "rb") as f:
                raw = json.loads(f.read().decode("utf-8"))
            rows = [_slim(r) for r in raw.get("rows", [])]
            if len(rows) < 100:
                raise ValueError("rows too few: %d" % len(rows))
        except Exception as e:  # noqa: BLE001
            with self._lock:
                if not self.rows:
                    self.meta.update({"error": i18n.t(self.lang, "data.err.cache_unavailable", err=e), "ok": False})
                # A cache read failure must not erase a usable baseline/cache
                # status established earlier in this process.
            return bool(self.rows)
        st = raw.get("stats", {}) or {}
        mtime = os.path.getmtime(self.path)
        with self._lock:
            self.rows = rows
            self.stats = st
            self.meta.update({
                "scrape_time": st.get("scrape_time"),
                "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mtime)),
                "fetched_ts": mtime,
                "count": len(rows),
                "ok": True,
                "error": "",
                "warning": "",
                "warning_key": "",
                "warning_args": {},
                "stale": False,
                "source": "本地缓存",
            })
        return True

    # ---------- 联网刷新 ----------
    def refresh(self):
        with self._lock:
            if self._refreshing:
                return False
            self._refreshing = True
        try:
            data, errors = None, []
            pool = ThreadPoolExecutor(max_workers=min(6, len(DATA_URLS)))
            futs = {pool.submit(_fetch_url, url): url for url in DATA_URLS}
            try:
                for fut in as_completed(futs):
                    url = futs[fut]
                    try:
                        data = fut.result()
                        break
                    except Exception as e:  # noqa: BLE001
                        errors.append("%s: %s" % (url, e))
            finally:
                for fut in futs:
                    fut.cancel()
                pool.shutdown(wait=False, cancel_futures=True)
            if data is None:
                raise RuntimeError(i18n.t(self.lang, "data.err.all_sources_failed",
                                          errors=("; ".join(errors[-3:]) or "unknown")))

            os.makedirs(self.cache_dir, exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, self.path)

            if self.load():
                with self._lock:
                    self.meta["source"] = "在线刷新"
                    self.meta["stale"] = False
                    self.meta["warning"] = ""
                    self.meta["warning_key"] = ""
                    self.meta["warning_args"] = {}
                return True
            return False
        except Exception as e:  # noqa: BLE001
            with self._lock:
                if self.rows:
                    # 有缓存/基线就继续用，不把「刷新失败」当成「程序不可用」。
                    self.meta["ok"] = True
                    self.meta["error"] = ""
                    self.meta["stale"] = True
                    self._warn("data.warn.refresh_failed",
                               source=self.meta.get("source") or "现有数据", n=len(self.rows))
                else:
                    self.meta["error"] = i18n.t(self.lang, "data.err.refresh_failed", err=e)
                    self.meta["ok"] = False
            return bool(self.rows)
        finally:
            with self._lock:
                self._refreshing = False

    def is_stale(self, max_age_sec=2 * 3600):
        with self._lock:
            ts = self.meta.get("fetched_ts")
            return (not self.meta.get("ok")) or self.meta.get("stale") or (ts is None) or (time.time() - ts > max_age_sec)
