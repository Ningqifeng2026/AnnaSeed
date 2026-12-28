"""qbapi.py — qBittorrent WebUI API v2 兼容子集（PeerBanHelper 等反吸血工具专用）。

PeerBanHelper（PBH）只能通过 qBittorrent 的 WebUI API 连接下载器；AnnaSeed 内嵌 libtorrent，
本来没有这个 API，所以 PBH 连不上。这里用 AnnaSeed 的引擎与任务数据实现了 PBH 实际会调用的
接口子集（字段名/格式按 PBH 的 qBittorrent 适配器对齐）：

    POST /api/v2/auth/login            登录（校验 AnnaSeed 设置里的 pbh_user / pbh_pass）
    GET  /api/v2/app/version           伪装 "v4.6.7"（PBH 要求 >= 4.5.0）
    GET  /api/v2/app/webapiVersion     "2.9.3"
    GET  /api/v2/app/buildInfo         libtorrent 字段非空（PBH 用它判断登录是否成功）
    GET  /api/v2/app/preferences       banned_IPs / up_limit / dl_limit / listen_port
    POST /api/v2/app/setPreferences    banned_IPs / up_limit / dl_limit / listen_port
    GET  /api/v2/torrents/info         任务列表（filter / limit / offset）
    GET  /api/v2/torrents/properties   单任务属性（is_private / piece_size / pieces_have / completed）
    GET  /api/v2/torrents/trackers     tracker 列表
    GET  /api/v2/sync/maindata         全局流量（server_state）
    GET  /api/v2/sync/torrentPeers     单任务 peer 列表
    GET  /api/v2/transfer/info         全局速率
    POST /api/v2/transfer/banPeers     封禁 peer IP（PBH 增量封禁）
    POST /api/v2/torrents/addTrackers  加 tracker
    POST /api/v2/torrents/removeTrackers  删 tracker

不做的：添加/删除种子、文件选择、分类/标签等（PBH 不会对 AnnaSeed 调用；返回 404/200 空）。
"""
from __future__ import annotations

import ipaddress
import json
import os
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import libtorrent as lt

import i18n

QB_VERSION = "v4.6.7"          # 对 PBH 伪装的 qBittorrent 版本（>= 4.5.0 才被接受）
QB_WEBAPI_VERSION = "2.9.3"

# libtorrent peer_info.flags 位（2.1.x）
_F_INTERESTING = 0x01
_F_CHOKED = 0x02
_F_REMOTE_INTERESTED = 0x04
_F_REMOTE_CHOKED = 0x08
_F_LOCAL = 0x20
_F_SEED = 0x400
_F_OPTIMISTIC = 0x800
_F_SNUBBED = 0x1000
_F_RC4 = 0x80000
_F_PLAIN = 0x100000

_QB_STATE = {
    "queued_for_checking": "checkingUP",
    "checking_files": "checkingUP",
    "checking_resume_data": "checkingUP",
    "downloading_metadata": "metaDL",
    "allocating": "stalledDL",
    "downloading": "downloading",
    "finished": "uploading",
    "seeding": "uploading",
}


# --------------------------------------------------------------------- helpers
def _parse_ip_entry(entry):
    """把 '1.2.3.4' / '1.2.3.0/24' / '1.2.3.4-1.2.3.9' 统一成 (first, last)。失败返回 None。"""
    e = str(entry or "").strip()
    if not e:
        return None
    try:
        if "/" in e:
            net = ipaddress.ip_network(e, strict=False)
            return str(net.network_address), str(net.broadcast_address)
        if "-" in e:
            a, b = [x.strip() for x in e.split("-", 1)]
            ipaddress.ip_address(a)
            ipaddress.ip_address(b)
            return a, b
        ipaddress.ip_address(e)
        return e, e
    except ValueError:
        return None


def _peer_flags(p):
    """按 qBittorrent / libtorrent 的 flag 字符集拼字符串（PBH 的 PeerFlag 按此解析）。"""
    f = p.get("flags", 0)
    s = []
    if f & _F_INTERESTING:
        s.append("d" if f & _F_CHOKED else "D")
    if f & _F_REMOTE_INTERESTED:
        s.append("u" if f & _F_CHOKED else "U")
    if not (f & _F_REMOTE_CHOKED):
        s.append("K")
    if f & _F_OPTIMISTIC:
        s.append("O")
    if f & _F_SNUBBED:
        s.append("S")
    if not p.get("outgoing", True):
        s.append("I")
    if f & _F_SEED:
        s.append("H")
    if f & _F_LOCAL:
        s.append("L")
    if f & _F_RC4:
        s.append("E")
    if f & _F_PLAIN:
        s.append("e")
    return " ".join(s)


def _qb_state(raw_state, phase, st):
    if phase == "failed":
        return "error"
    if phase == "pending":
        return "queuedDL"
    if not st:
        return "stalledDL"
    q = _QB_STATE.get(raw_state, "unknown")
    if raw_state == "downloading" and not (st.get("peers") or 0):
        return "stalledDL"
    return q


def _gb_to_bytes(gb):
    try:
        return int(float(gb or 0) * 1e9)
    except (TypeError, ValueError):
        return 0


# ------------------------------------------------------------------- data view
def torrents_payload(app):
    """把 AnnaSeed 的任务列表翻译成 qBittorrent /torrents/info 的数组。"""
    with app.lock:
        recs = list(app.state["torrents"].values())
        sts = dict(app._last_status or {})
        settings = dict(app.settings)
    out = []
    for rec in recs:
        btih = str(rec.get("btih", "")).lower()
        phase = rec.get("phase", "pending")
        st = sts.get(btih) if phase == "active" else None
        extra = app.engine.torrent_extra(btih) if phase == "active" else {}
        size = int((st or {}).get("total") or 0) or _gb_to_bytes(rec.get("size"))
        done = int((st or {}).get("done") or 0)
        downloaded = int(extra.get("total_download", 0) or (st or {}).get("downloaded", 0) or 0)
        uploaded = int(extra.get("total_upload", 0) or (st or {}).get("uploaded", 0) or 0)
        progress = float((st or {}).get("progress", 0.0) or 0.0)
        ratio = (uploaded / downloaded) if downloaded else 0.0
        added_on = int(rec.get("added_at") or 0)
        seeding_since = int(rec.get("activated_at") or 0)
        out.append({
            "hash": btih,
            "name": rec.get("name", ""),
            "size": size,
            "total_size": size,
            "progress": progress,
            "dlspeed": int((st or {}).get("download_rate", 0) or 0),
            "upspeed": int((st or {}).get("upload_rate", 0) or 0),
            "downloaded": downloaded,
            "uploaded": uploaded,
            "downloaded_session": downloaded,
            "uploaded_session": uploaded,
            "completed": done,
            "dl_limit": 0,
            "up_limit": 0,
            "piece_size": int(extra.get("piece_length", 0) or 0),
            "pieces_have": int(extra.get("pieces_have", 0) or 0),
            "pieces": int(extra.get("num_pieces", 0) or 0),
            "ratio": ratio,
            "state": _qb_state((st or {}).get("state", ""), phase, st),
            "category": "",
            "tags": "",
            "force_start": False,
            "infohash_v1": btih,
            "infohash_v2": "",
            "is_private": bool(extra.get("is_private", False)),
            "num_seeds": int((st or {}).get("seeds", 0) or 0),
            "num_leechs": int((st or {}).get("peers", 0) or 0),
            "save_path": rec.get("save_path", settings.get("save_path", "")),
            "added_on": added_on,
            "completion_on": 0,
            "seeding_time": max(0, int(time.time()) - seeding_since) if phase == "active" else 0,
            "eta": 0,
            "tracker": "",
        })
    return out


def torrent_properties(app, btih):
    btih = str(btih or "").lower()
    with app.lock:
        rec = app.state["torrents"].get(btih)
    if not rec:
        return None
    extra = app.engine.torrent_extra(btih)
    st = (app._last_status or {}).get(btih) or {}
    return {
        "hash": btih,
        "save_path": rec.get("save_path", ""),
        "is_private": bool(extra.get("is_private", False)),
        "piece_size": int(extra.get("piece_length", 0) or 0),
        "pieces_have": int(extra.get("pieces_have", 0) or 0),
        "pieces_num": int(extra.get("num_pieces", 0) or 0),
        "completed": int(st.get("done", 0) or 0),
        "total_size": int(st.get("total", 0) or 0) or _gb_to_bytes(rec.get("size")),
        "total_downloaded": int(extra.get("total_download", 0) or 0),
        "total_uploaded": int(extra.get("total_upload", 0) or 0),
        "seeds": int(st.get("seeds", 0) or 0),
        "peers": int(st.get("peers", 0) or 0),
    }


def peers_payload(app, btih):
    btih = str(btih or "").lower()
    peers = {}
    for p in app.engine.peers(btih):
        key = "%s:%d" % (p["ip"], p["port"])
        peers[key] = {
            "ip": p["ip"],
            "port": p["port"],
            "client": p["client"],
            "connection": "TCP",
            "dl_speed": p["dl_speed"],
            "up_speed": p["up_speed"],
            "downloaded": p["downloaded"],
            "uploaded": p["uploaded"],
            "progress": p["progress"],
            "flags": _peer_flags(p),
            "flags_desc": "",
            "peer_id_client": "",
            "reachable": True,
            "relevance": 1.0,
        }
    return peers


def preferences_payload(app):
    s = app.settings
    return {
        "banned_IPs": "\n".join(app.engine.ip_bans),
        "shadow_ban_enabled": False,
        "dl_limit": int(s.get("download_limit_kb") or 0) * 1024,
        "up_limit": int(s.get("upload_limit_kb") or 0) * 1024,
        "alt_dl_limit": 0,
        "alt_up_limit": 0,
        "listen_port": int(app.engine.listen_port() or s.get("listen_port") or 6881),
    }


def maindata_payload(app):
    eng = app.engine
    with app.lock:
        sts = list((app._last_status or {}).values())
    ul_rate = sum(int(s.get("upload_rate", 0) or 0) for s in sts)
    dl_rate = sum(int(s.get("download_rate", 0) or 0) for s in sts)
    return {
        "rid": app.qb_rid(),
        "full_update": True,
        "torrents": {},
        "categories": {},
        "tags": {},
        "server_state": {
            "alltime_dl": int(eng.alltime_download()),
            "alltime_ul": int(eng.alltime_upload()),
            "dl_info_speed": dl_rate,
            "up_info_speed": ul_rate,
            "dl_rate_limit": int(app.settings.get("download_limit_kb") or 0) * 1024,
            "up_rate_limit": int(app.settings.get("upload_limit_kb") or 0) * 1024,
            "connection_status": "connected",
            "queueing": True,
            "use_alt_speed_limits": False,
            "free_space_on_disk": -1,
        },
    }


# ----------------------------------------------------------------- HTTP handler
class QBHandler(BaseHTTPRequestHandler):
    server_version = "qBittorrent/4.6.7"
    protocol_version = "HTTP/1.1"
    app = None

    # ---- plumbing
    def log_message(self, fmt, *args):  # 静音
        pass

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8", extra_headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if body and self.command != "HEAD":
                self.wfile.write(body)
        except Exception:  # noqa: BLE001
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def _raw(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        try:
            return self.rfile.read(n) if n > 0 else b""
        except Exception:  # noqa: BLE001
            return b""

    def _form(self, raw):
        try:
            q = parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)
        except Exception:  # noqa: BLE001
            return {}
        return {k: v[-1] for k, v in q.items()}

    def _cookie_sid(self):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "SID":
                return v
        return ""

    def _sids(self):
        if not hasattr(self.server, "sids"):
            self.server.sids = set()
        return self.server.sids

    def _is_loopback(self):
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def _authed(self):
        # 只绑 127.0.0.1 时本机直连即可；绑到局域网/0.0.0.0 时必须带登录后的 SID
        if self._is_loopback() and not self.app.settings.get("pbh_lan"):
            return True
        sid = self._cookie_sid()
        return bool(sid) and sid in self._sids()

    def _route(self):
        path = urlparse(self.path).path
        if "//" in path:
            path = path.replace("//", "/")
        q = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        return path, {k: v[-1] for k, v in q.items()}

    # ---- app info
    def _h_version(self):
        self._send(200, QB_VERSION)

    def _h_webapi(self):
        self._send(200, QB_WEBAPI_VERSION)

    def _h_buildinfo(self):
        self._json({
            "bitness": 64,
            "boost": "1.83.0",
            "libtorrent": str(lt.version),
            "openssl": "3.0.0",
            "platform": "macOS" if sys.platform == "darwin" else ("Windows" if os.name == "nt" else "Linux"),
            "qt": "6.5.0",
            "zlib": "1.2.13",
        })

    def _h_preferences(self):
        self._json(preferences_payload(self.app))

    def _h_setpreferences(self, raw):
        form = self._form(raw)
        blob = form.get("json", "")
        try:
            prefs = json.loads(blob) if blob else {}
        except Exception:  # noqa: BLE001
            prefs = {}
        if not isinstance(prefs, dict):
            prefs = {}
        self.app.apply_qb_preferences(prefs)
        self._send(200, "")

    # ---- torrents
    def _h_torrents_info(self, q):
        rows = torrents_payload(self.app)
        try:
            offset = max(0, int(q.get("offset", 0) or 0))
        except ValueError:
            offset = 0
        try:
            limit = int(q.get("limit", 0) or 0)
        except ValueError:
            limit = 0
        rows = rows[offset:offset + limit] if limit > 0 else rows[offset:]
        self._json(rows)

    def _h_torrents_properties(self, q):
        props = torrent_properties(self.app, q.get("hash", ""))
        if props is None:
            self._send(404, "Not Found")
            return
        self._json(props)

    def _h_torrents_trackers(self, q):
        self._json(self.app.engine.torrent_trackers(q.get("hash", "")))

    def _h_torrents_add_trackers(self, raw):
        form = self._form(raw)
        btih = form.get("hash", "")
        urls = [u.strip() for u in form.get("urls", "").split("\n") if u.strip()]
        for u in urls:
            self.app.engine.add_tracker(btih, u)
        self._send(200, "")

    def _h_torrents_remove_trackers(self, raw):
        form = self._form(raw)
        btih = form.get("hash", "")
        urls = [u.strip() for u in form.get("urls", "").split("|") if u.strip()]
        for u in urls:
            self.app.engine.remove_tracker(btih, u)
        self._send(200, "")

    def _h_sync_maindata(self):
        self._json(maindata_payload(self.app))

    def _h_sync_torrent_peers(self, q):
        self._json({
            "rid": self.app.qb_rid(),
            "full_update": True,
            "peers": peers_payload(self.app, q.get("hash", "")),
            "show_flags": True,
        })

    def _h_transfer_info(self):
        md = maindata_payload(self.app)["server_state"]
        self._json({
            "dl_info_speed": md["dl_info_speed"],
            "up_info_speed": md["up_info_speed"],
            "dl_info_data": md["alltime_dl"],
            "up_info_data": md["alltime_ul"],
            "dl_rate_limit": md["dl_rate_limit"],
            "up_rate_limit": md["up_rate_limit"],
            "connection_status": "connected",
        })

    # ---- auth / bans
    def _h_login(self, raw):
        form = self._form(raw)
        u = form.get("username", "")
        p = form.get("password", "")
        s = self.app.settings
        if u == str(s.get("pbh_user", "")) and p == str(s.get("pbh_pass", "")):
            sid = secrets.token_hex(16)
            self._sids().add(sid)
            self._send(200, "Ok.", extra_headers={
                "Set-Cookie": "SID=%s; Path=/; HttpOnly" % sid,
            })
            self.app.log(i18n.app_tr(self.app, "qbapi.logged_in", user=self.client_address[0]))
        else:
            self.app.log(i18n.app_tr(self.app, "qbapi.login_failed", user=self.client_address[0]))
            self._send(200, "Fails.")

    def _h_ban_peers(self, raw):
        form = self._form(raw)
        raw_peers = form.get("peers", "")
        ips = []
        for item in raw_peers.replace(",", "|").split("|"):
            item = item.strip()
            if not item:
                continue
            ip = item
            if item.count(":") == 1:  # ip:port
                ip = item.split(":", 1)[0]
            ips.append(ip)
        n = self.app.qb_ban_peers(ips)
        if n:
            self.app.log(i18n.app_tr(self.app, "qbapi.banned", n=n))
        self._send(200, "")

    # ---- dispatch
    def do_GET(self):  # noqa: N802
        path, q = self._route()
        if path == "/api/v2/app/version":
            return self._h_version()
        if path == "/api/v2/app/webapiVersion":
            return self._h_webapi()
        if path == "/api/v2/app/buildInfo":
            return self._h_buildinfo()
        if not self._authed():
            return self._send(403, "Forbidden")
        if path == "/api/v2/app/preferences":
            return self._h_preferences()
        if path == "/api/v2/torrents/info":
            return self._h_torrents_info(q)
        if path == "/api/v2/torrents/properties":
            return self._h_torrents_properties(q)
        if path == "/api/v2/torrents/trackers":
            return self._h_torrents_trackers(q)
        if path == "/api/v2/sync/maindata":
            return self._h_sync_maindata()
        if path == "/api/v2/sync/torrentPeers":
            return self._h_sync_torrent_peers(q)
        if path == "/api/v2/transfer/info":
            return self._h_transfer_info()
        return self._send(404, "Not Found")

    def do_POST(self):  # noqa: N802
        path, _q = self._route()
        raw = self._raw()
        if path == "/api/v2/auth/login":
            return self._h_login(raw)
        if not self._authed():
            return self._send(403, "Forbidden")
        if path == "/api/v2/app/setPreferences":
            return self._h_setpreferences(raw)
        if path == "/api/v2/transfer/banPeers":
            return self._h_ban_peers(raw)
        if path == "/api/v2/torrents/addTrackers":
            return self._h_torrents_add_trackers(raw)
        if path == "/api/v2/torrents/removeTrackers":
            return self._h_torrents_remove_trackers(raw)
        return self._send(404, "Not Found")


# ------------------------------------------------------------------ server ctl
class QBCompatServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, handler):
        super().__init__(addr, handler)
        self.sids = set()


def make_server(app, port, bind="127.0.0.1"):
    handler = type("QBHandlerBound", (QBHandler,), {"app": app})
    return QBCompatServer((bind, int(port)), handler)


def start_server(app, port, bind="127.0.0.1"):
    srv = make_server(app, port, bind)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.3},
                         daemon=True, name="annaseed-qbapi")
    t.start()
    return srv
