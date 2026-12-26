"""手工重启恢复测试：add → 等 8 秒 → 退出 → 由外部重启后再跑本脚本 phase2 检查恢复情况。"""
import json
import sys
import time
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"
MODE = sys.argv[2] if len(sys.argv) > 2 else "phase1"


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def post(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body or {}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    if MODE == "phase1":
        r = post("/api/recommend")
        assert r["ok"], r
        first = r["items"][0]
        print("pick:", first["name"][:60], first["size"], "GB")
        print("start ->", post("/api/start", {"btihs": [first["btih"]]}))
        for i in range(4):
            time.sleep(2)
            s = get("/api/state")
            t = s["torrents"][0]
            print("  t+%ds state=%s progress=%.1f%% uploaded=%s" % ((i + 1) * 2, t["state"], t["progress"] * 100, t["uploaded"]))
        print("quit ->", post("/api/quit"))
    else:
        s = None
        for i in range(10):
            time.sleep(2)
            s = get("/api/state")
            if s["torrents"]:
                t = s["torrents"][0]
                print("after restart t+%ds: phase=%s state=%s progress=%.1f%% uploaded=%s peers=%s" % (
                    (i + 1) * 2, t["phase"], t["state"], t["progress"] * 100, t["uploaded"], t["peers"]))
                if t["state"] in ("seeding", "downloading"):
                    break
            else:
                print("no torrents yet")
        print("logs:")
        for line in s["logs"][-6:]:
            print("   ", line)


if __name__ == "__main__":
    main()
