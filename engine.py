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
    def __init__(self, port=6881, upload_bps=0, download_bps=0, log=None):
        self.log = log or (lambda *a, **k: None)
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
            "user_agent": "AnnaSeed/0.1",
        })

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
                    errors.append("resume 不可用，改用磁力：%s" % e)
                    atp = None
            if atp is None:
                atp = lt.parse_magnet_uri(magnet)
                atp.save_path = save_path
            try:
                h = self._session.add_torrent(atp)
            except Exception as e:  # noqa: BLE001
                raise RuntimeError("add_torrent 失败：%s" % e) from e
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
                self.log("remove_torrent 失败：%s" % e)
            return True

    # ---------------------------------------------------------------- limits
    def apply_limits(self, upload_bps=0, download_bps=0):
        try:
            self._session.apply_settings({
                "upload_rate_limit": int(upload_bps or 0),
                "download_rate_limit": int(download_bps or 0),
            })
        except Exception as e:  # noqa: BLE001
            self.log("apply_settings 失败：%s" % e)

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
                "state_zh": STATE_ZH.get(state, state),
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
                    self.log("监听失败：%s" % self.listen_msg)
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
            self.log("写 resume 失败：%s" % e)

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
