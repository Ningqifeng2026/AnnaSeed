"""engine.py — libtorrent 引擎封装（AnnaSeed 的“BT 壳”内核）。

只做三件事：加种、查状态、存 resume；选种/调度/界面在 app.py 与 webui.py。
"""
from __future__ import annotations

import os
import threading
import time
import warnings
from collections import deque

warnings.filterwarnings("ignore")

import libtorrent as lt  # noqa: E402

import i18n  # noqa: E402

STATE_ZH = {
    "queued_for_checking": "校验中",
    "checking_files": "校验中",
    "checking_resume_data": "校验中",
    "downloading_metadata": "获取元数据",
    "allocating": "分配空间",
    "downloading": "下载中",
    "finished": "下载中",
    "seeding": "做种中",
}

_DL_STATES = ("downloading_metadata", "checking_files", "checking_resume_data",
              "queued_for_checking", "allocating", "downloading", "finished")


class TorrentEngine:
    def __init__(self, port=6881, upload_bps=0, download_bps=0, log=None, lang="zh"):
        self.log = log or (lambda *a, **k: None)
        self.lang = lang
        self.port = int(port or 6881)
        self._lock = threading.RLock()
        self._handles = {}     # btih -> handle
        self._reverse = {}     # handle -> btih
        self.incoming = 0
        self.last_incoming = 0.0
        self._incoming_ts = deque(maxlen=4000)
        self.external_ip = ""
        self.resume_cb = None  # fn(btih, bytes)
        # 网络诊断用
        self.portmap_ok = None   # None=还没消息 / True=UPnP 或 NAT-PMP 映射成功 / False=失败
        self.portmap_msg = ""
        self.listen_ok = True
        self.listen_msg = ""
        # qBittorrent 兼容接口（PBH）用的 IP 封禁表（覆盖式，来自 ip_filter）
        self.ip_bans = []

        mask = (int(lt.alert.category_t.error_notification)
                | int(lt.alert.category_t.status_notification)
                | int(lt.alert.category_t.incoming_request_notification)
                | int(lt.alert.category_t.connect_notification)
                | int(lt.alert.category_t.port_mapping_notification)
                | int(lt.alert.category_t.dht_notification))

        self._session = lt.session({
            "listen_interfaces": "0.0.0.0:%d" % self.port,
            "enable_dht": True,
            "enable_lsd": True,
            "enable_upnp": True,
            "enable_natpmp": True,
            "upload_rate_limit": int(upload_bps or 0),
            "download_rate_limit": int(download_bps or 0),
            "alert_mask": mask,
            # 默认 active_seeds=5 会把做种限制在 5 个任务，必须放开
            "active_seeds": 1000000,
            "active_limit": 1000000,
            "active_downloads": 1000000,
            "active_checking": 16,
            "user_agent": "AnnaSeed/0.5",
        })

    def tr(self, key, **kw):
        """按当前语言取文案（供日志 / 异常消息使用）。"""
        return i18n.t(self.lang, key, **kw)

    # ------------------------------------------------------------------ add
    def add(self, btih, magnet, save_path, resume_blob=None):
        with self._lock:
            h = self._handles.get(btih)
            if h is not None:
                return h
            os.makedirs(save_path, exist_ok=True)
            errors = []
            atp = None
            if resume_blob:
                try:
                    atp = lt.read_resume_data(resume_blob)
                    atp.save_path = save_path
                except Exception as e:  # noqa: BLE001
                    errors.append(self.tr("engine.resume_fallback", err=e))
                    atp = None
            if atp is None:
                atp = lt.parse_magnet_uri(magnet)
                atp.save_path = save_path
            try:
                h = self._session.add_torrent(atp)
            except Exception as e:  # noqa: BLE001
                raise RuntimeError(self.tr("engine.add_failed", err=e)) from e
            self._handles[btih] = h
            self._reverse[h] = btih
            if errors:
                self.log(errors[0])
            return h

    # --------------------------------------------------------------- remove
    def remove(self, btih, delete_files=False):
        with self._lock:
            h = self._handles.pop(btih, None)
            if h is None:
                return False
            self._reverse.pop(h, None)
            try:
                if delete_files:
                    self._session.remove_torrent(h, self._session.delete_files)
                else:
                    self._session.remove_torrent(h)
            except Exception as e:  # noqa: BLE001
                self.log(self.tr("engine.remove_failed", err=e))
            return True

    # ---------------------------------------------------------------- limits
    def apply_limits(self, upload_bps=0, download_bps=0):
        try:
            self._session.apply_settings({
                "upload_rate_limit": int(upload_bps or 0),
                "download_rate_limit": int(download_bps or 0),
            })
        except Exception as e:  # noqa: BLE001
            self.log(self.tr("engine.apply_failed", err=e))

    # ------------------------------------------------------------ resume save
    def save_resume_all(self):
        with self._lock:
            handles = list(self._handles.values())
        for h in handles:
            try:
                h.save_resume_data(lt.save_resume_flags_t.save_info_dict)
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------ poll
    def poll(self):
        """返回 {btih: status}，同时消费 alerts。每次 tick 调一次。"""
        out = {}
        with self._lock:
            items = list(self._handles.items())
        for btih, h in items:
            try:
                st = h.status()
            except Exception:  # noqa: BLE001
                continue
            errc = ""
            try:
                if st.errc is not None and st.errc.value() != 0:
                    errc = st.errc.message() or "error(%d)" % st.errc.value()
            except Exception:  # noqa: BLE001
                errc = ""
            total = int(st.total or 0)
            done = int(st.total_done or 0)
            state = str(st.state)
            out[btih] = {
                "state": state,
                "state_zh": i18n.state_label(state, self.lang),
                "has_meta": bool(st.has_metadata),
                "name": st.name if st.has_metadata else "",
                "total": total,
                "done": done,
                "progress": (done / total) if total else 0.0,
                "uploaded": int(st.all_time_upload or 0),
                "downloaded": int(st.all_time_download or 0),
                "upload_rate": int(st.upload_rate or 0),
                "download_rate": int(st.download_rate or 0),
                "peers": int(st.num_peers or 0),
                "seeds": int(st.num_seeds or 0),
                "errc": errc,
                "is_seeding": bool(st.is_seeding),
            }

        for a in self._session.pop_alerts():
            n = type(a).__name__
            if n == "incoming_connection_alert":
                self.incoming += 1
                now = time.time()
                self.last_incoming = now
                self._incoming_ts.append(now)
            elif n == "save_resume_data_alert":
                self._on_resume(a)
            elif n == "save_resume_data_failed_alert":
                pass
            elif n == "external_ip_alert":
                try:
                    self.external_ip = str(a.external_address)
                except Exception:  # noqa: BLE001
                    pass
            elif n == "listen_failed_alert":
                self.listen_ok = False
                try:
                    self.listen_msg = a.message()
                    self.log(self.tr("engine.listen_failed", err=self.listen_msg))
                except Exception:  # noqa: BLE001
                    pass
            elif n == "listen_succeeded_alert":
                self.listen_ok = True
                self.listen_msg = ""
            elif n == "portmap_alert":
                self.portmap_ok = True
                try:
                    self.portmap_msg = a.message()
                except Exception:  # noqa: BLE001
                    self.portmap_msg = ""
            elif n == "portmap_error_alert":
                self.portmap_ok = False
                try:
                    self.portmap_msg = a.message()
                except Exception:  # noqa: BLE001
                    self.portmap_msg = ""
        return out

    def incoming_recent(self, seconds=600):
        """最近 seconds 秒内收到的入站连接数（判断端口是否可达的旁证）。"""
        cutoff = time.time() - seconds
        return sum(1 for t in list(self._incoming_ts) if t > cutoff)

    def _on_resume(self, a):
        try:
            btih = self._reverse.get(a.handle)
            if not btih or self.resume_cb is None:
                return
            blob = lt.bencode(lt.write_resume_data(a.params))
            self.resume_cb(btih, blob)
        except Exception as e:  # noqa: BLE001
            self.log(self.tr("engine.resume_write_failed", err=e))

    # -------------------------------------------------------------- shutdown
    def shutdown(self):
        with self._lock:
            n = len(self._handles)
            try:
                self._session.pause()
            except Exception:  # noqa: BLE001
                pass
            for h in list(self._handles.values()):
                try:
                    h.save_resume_data(lt.save_resume_flags_t.save_info_dict)
                except Exception:  # noqa: BLE001
                    pass
        deadline = time.time() + 8
        pending = n
        while time.time() < deadline and pending > 0:
            time.sleep(0.2)
            for a in self._session.pop_alerts():
                nn = type(a).__name__
                if nn == "save_resume_data_alert":
                    self._on_resume(a)
                    pending -= 1
                elif nn == "save_resume_data_failed_alert":
                    pending -= 1

    def listen_port(self):
        try:
            return self._session.listen_port()
        except Exception:  # noqa: BLE001
            return self.port

    # ---------------------------------------------- qB 兼容接口（PeerBanHelper）
    def handle(self, btih):
        with self._lock:
            return self._handles.get(str(btih or "").lower())

    def _extra_inner(self, h):
        out = {"piece_length": 0, "pieces_have": 0, "num_pieces": 0, "is_private": False,
               "total_download": 0, "total_upload": 0}
        try:
            st = h.status()
        except Exception:  # noqa: BLE001
            return out
        try:
            tf = st.torrent_file
            if tf is not None:
                out["piece_length"] = int(tf.piece_length() or 0)
                out["is_private"] = bool(tf.priv())
        except Exception:  # noqa: BLE001
            pass
        try:
            pieces = st.pieces or []
            out["pieces_have"] = sum(1 for x in pieces if x)
            out["num_pieces"] = len(pieces)
        except Exception:  # noqa: BLE001
            pass
        out["total_download"] = int(getattr(st, "total_download", 0) or 0)
        out["total_upload"] = int(getattr(st, "total_upload", 0) or 0)
        return out

    def torrent_extra(self, btih):
        """qBittorrent API 需要但 poll() 没带的字段（piece / private / 累计流量）。"""
        h = self.handle(btih)
        if h is None:
            return {"piece_length": 0, "pieces_have": 0, "num_pieces": 0, "is_private": False,
                    "total_download": 0, "total_upload": 0}
        return self._extra_inner(h)

    def peers(self, btih):
        """当前 peer 列表（给 /sync/torrentPeers 用）。"""
        h = self.handle(btih)
        if h is None:
            return []
        try:
            infos = h.get_peer_info()
        except Exception:  # noqa: BLE001
            return []
        out = []
        for p in infos:
            try:
                out.append({
                    "ip": str(p.ip),
                    "port": int(getattr(p, "port", 0) or 0),
                    "client": str(getattr(p, "client", "") or ""),
                    "flags": int(getattr(p, "flags", 0) or 0),
                    "outgoing": bool(getattr(p, "outgoing_connection", False)),
                    "dl_speed": int(getattr(p, "down_speed", 0) or 0),
                    "up_speed": int(getattr(p, "up_speed", 0) or 0),
                    "downloaded": int(getattr(p, "total_download", 0) or 0),
                    "uploaded": int(getattr(p, "total_upload", 0) or 0),
                    "progress": float(getattr(p, "progress", 0.0) or 0.0),
                })
            except Exception:  # noqa: BLE001
                continue
        return out

    def torrent_trackers(self, btih):
        h = self.handle(btih)
        if h is None:
            return []
        try:
            return [{"url": str(t.url), "tier": int(getattr(t, "tier", 0) or 0)}
                    for t in h.trackers()]
        except Exception:  # noqa: BLE001
            return []

    def add_tracker(self, btih, url):
        h = self.handle(btih)
        if h is None or not url:
            return False
        try:
            h.add_tracker(url)
            return True
        except Exception as e:  # noqa: BLE001
            self.log(self.tr("engine.add_tracker_failed", err=e))
            return False

    def remove_tracker(self, btih, url):
        h = self.handle(btih)
        if h is None or not url:
            return False
        try:
            keep = [t for t in h.trackers() if str(t.url) != url]
            h.replace_trackers(keep)
            return True
        except Exception as e:  # noqa: BLE001
            self.log(self.tr("engine.remove_tracker_failed", err=e))
            return False

    def alltime_download(self):
        try:
            return int(self._session.status().total_download or 0)
        except Exception:  # noqa: BLE001
            return 0

    def alltime_upload(self):
        try:
            return int(self._session.status().total_upload or 0)
        except Exception:  # noqa: BLE001
            return 0

    def _apply_ip_filter(self):
        ipf = lt.ip_filter()
        n = 0
        for entry in self.ip_bans:
            try:
                if "/" in entry:
                    import ipaddress
                    net = ipaddress.ip_network(entry, strict=False)
                    ipf.add_rule(str(net.network_address), str(net.broadcast_address), 1)
                elif "-" in entry:
                    a, b = [x.strip() for x in entry.split("-", 1)]
                    ipf.add_rule(a, b, 1)
                else:
                    ipf.add_rule(entry, entry, 1)
                n += 1
            except Exception as e:  # noqa: BLE001
                self.log(self.tr("engine.ipban_bad", entry=entry, err=e))
        try:
            self._session.set_ip_filter(ipf)
        except Exception as e:  # noqa: BLE001
            self.log(self.tr("engine.ipfilter_failed", err=e))
        return n

    def set_ip_bans(self, entries):
        """覆盖式设置 IP 封禁（PBH 的 banned_IPs）。返回生效条数。"""
        clean = []
        seen = set()
        for e in entries or []:
            e = str(e or "").strip()
            if e and e not in seen:
                seen.add(e)
                clean.append(e)
        self.ip_bans = clean
        return self._apply_ip_filter()

    def add_ip_bans(self, entries):
        """增量追加 IP 封禁（PBH 的 banPeers）。返回新增条数。"""
        have = set(self.ip_bans)
        added = []
        for e in entries or []:
            e = str(e or "").strip()
            if e and e not in have:
                have.add(e)
                added.append(e)
        if added:
            self.ip_bans = self.ip_bans + added
            self._apply_ip_filter()
        return len(added)

    def set_listen_port(self, port):
        try:
            port = int(port)
            if not (0 < port < 65536):
                return False
            self._session.listen_on(port, port)
            self.port = port
            return True
        except Exception as e:  # noqa: BLE001
            self.log(self.tr("engine.port_change_failed", err=e))
            return False
