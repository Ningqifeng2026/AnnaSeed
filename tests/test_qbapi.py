"""PeerBanHelper-facing qBittorrent WebUI API compatibility tests."""
import http.cookiejar
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import qbapi  # noqa: E402


class FakeEngine:
    ip_bans = ["203.0.113.9"]

    def __init__(self):
        self.bans = []
        self.preferences = []

    def listen_port(self):
        return 6881

    def alltime_download(self):
        return 123

    def alltime_upload(self):
        return 456

    def torrent_trackers(self, _btih):
        return []

    def peers(self, _btih):
        return []

    def add_tracker(self, btih, url):
        self.bans.append(("add", btih, url))

    def remove_tracker(self, btih, url):
        self.bans.append(("remove", btih, url))

    def qb_ban_peers(self, ips):
        self.bans.append(("ban", ips))
        return len(ips)

    def apply_qb_preferences(self, prefs):
        self.preferences.append(prefs)


class FakeApp:
    def __init__(self):
        self.settings = {
            "pbh_user": "annaseed",
            "pbh_pass": "annaseed",
            "pbh_lan": False,
            "download_limit_kb": 0,
            "upload_limit_kb": 0,
            "listen_port": 6881,
        }
        self.lock = threading.RLock()
        self.state = {"torrents": {}}
        self._last_status = {}
        self.engine = FakeEngine()
        self.logs = []

    def log(self, message):
        self.logs.append(message)

    def qb_rid(self):
        return 1

    def qb_ban_peers(self, ips):
        return self.engine.qb_ban_peers(ips)

    def apply_qb_preferences(self, prefs):
        self.engine.apply_qb_preferences(prefs)


class QBAPITests(unittest.TestCase):
    def setUp(self):
        self.app = FakeApp()
        self.server = qbapi.make_server(self.app, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%d" % self.server.server_port
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, path, form=None, raw=None, opener=None):
        data = None
        if form is not None:
            data = urllib.parse.urlencode(form).encode("utf-8")
        elif raw is not None:
            data = raw
        req = urllib.request.Request(
            self.base + path,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        return (opener or self.opener).open(req, timeout=3)

    def test_public_identity_endpoints(self):
        self.assertEqual(self.request("/api/v2/app/version").read(), b"v4.6.7")
        self.assertEqual(self.request("/api/v2/app/webapiVersion").read(), b"2.9.3")
        info = json.loads(self.request("/api/v2/app/buildInfo").read())
        self.assertIn("libtorrent", info)
        self.assertTrue(info["libtorrent"])

    def test_login_and_read_endpoints(self):
        bad = self.request(
            "/api/v2/auth/login", {"username": "annaseed", "password": "wrong"}
        )
        self.assertEqual(bad.read(), b"Fails.")
        good = self.request(
            "/api/v2/auth/login", {"username": "annaseed", "password": "annaseed"}
        )
        self.assertEqual(good.read(), b"Ok.")
        prefs = json.loads(self.request("/api/v2/app/preferences").read())
        self.assertEqual(prefs["listen_port"], 6881)
        self.assertIn("203.0.113.9", prefs["banned_IPs"])
        self.assertEqual(json.loads(self.request("/api/v2/torrents/info").read()), [])
        self.assertEqual(json.loads(self.request("/api/v2/torrents/trackers?hash=x").read()), [])
        main = json.loads(self.request("/api/v2/sync/maindata").read())
        self.assertEqual(main["server_state"]["alltime_dl"], 123)
        self.assertEqual(main["server_state"]["alltime_ul"], 456)
        peers = json.loads(self.request("/api/v2/sync/torrentPeers?hash=x").read())
        self.assertEqual(peers["peers"], {})
        transfer = json.loads(self.request("/api/v2/transfer/info").read())
        self.assertEqual(transfer["connection_status"], "connected")

    def test_lan_mode_requires_cookie(self):
        self.app.settings["pbh_lan"] = True
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.request("/api/v2/app/preferences")
        self.assertEqual(ctx.exception.code, 403)
        self.request(
            "/api/v2/auth/login", {"username": "annaseed", "password": "annaseed"}
        )
        self.assertEqual(self.request("/api/v2/app/preferences").status, 200)

    def test_preferences_ban_peers_and_tracker_actions(self):
        prefs = json.dumps({
            "banned_IPs": "192.0.2.1\n198.51.100.0/24",
            "listen_port": 51413,
            "dl_limit": 1048576,
        })
        self.request("/api/v2/app/setPreferences", {"json": prefs})
        self.assertEqual(self.app.engine.preferences[-1]["listen_port"], 51413)
        self.request(
            "/api/v2/transfer/banPeers", {"peers": "203.0.113.7:6881|203.0.113.8"}
        )
        self.assertEqual(self.app.engine.bans[-1], ("ban", ["203.0.113.7", "203.0.113.8"]))
        self.request(
            "/api/v2/torrents/addTrackers",
            {"hash": "abc", "urls": "udp://tracker.one/announce\nudp://tracker.two/announce"},
        )
        self.request(
            "/api/v2/torrents/removeTrackers",
            {"hash": "abc", "urls": "udp://tracker.one/announce|udp://tracker.two/announce"},
        )
        self.assertIn(("add", "abc", "udp://tracker.one/announce"), self.app.engine.bans)
        self.assertIn(("remove", "abc", "udp://tracker.two/announce"), self.app.engine.bans)


if __name__ == "__main__":
    unittest.main()
