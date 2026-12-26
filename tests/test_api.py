"""手工 API 冒烟测试：先启动 AnnaSeed，再运行 python tests/test_api.py [base] [save_path]。"""
import json
import sys
import time
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def post(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body or {}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    s = get("/api/state")
    print("state ok:", s["ok"], "| data.ok:", s["data"]["ok"], "| count:", s["data"]["count"], "| scrape:", s["data"]["scrape_time"])
    print("summary:", s["summary"])
    print("net:", s["net"])

    # 1. 未同意时不允许开始
    r = post("/api/start", {"btihs": ["6a221ae4747d01fed363748b491f03a123c24030"]})
    print("start without consent ->", r)
    assert r["ok"] is False

    # 2. 同意 + 设置
    r = post("/api/settings", {"consent": True})
    print("consent ->", r)
    r = post("/api/settings", {
        "save_path": sys.argv[2] if len(sys.argv) > 2 else ".",
        "budget_gb": 0.15, "strategy": "smallest-first", "scope": "critical",
        "upload_limit_kb": 512, "download_limit_kb": 0, "max_downloads": 2,
        "metadata_timeout_min": 20, "listen_port": 6899, "skip_metadata": True,
    })
    print("settings ->", r)
    assert r["ok"]

    # 3. 推荐
    r = post("/api/recommend")
    assert r["ok"], r
    print("recommend: count=%d used=%.3f GB budget=%.3f GB" % (r["count"], r["used_gb"], r["budget_gb"]))
    for it in r["items"][:3]:
        print("  -", it["name"][:70], "|", it["size"], "GB |", it["danger"], "| seeders", it["seeders"])

    # 4. 选第一个（最小的）开始
    first = r["items"][0]
    r = post("/api/start", {"btihs": [first["btih"]]})
    print("start ->", r)
    assert r["ok"], r

    # 5. 观察 30 秒
    for i in range(10):
        time.sleep(3)
        s = get("/api/state")
        sm = s["summary"]
        t = s["torrents"][0]
        print("t+%02ds state=%s phase=%s prog=%.1f%% peers=%s seeds=%s up=%s | sum: seeding %d downloading %d pending %d failed %d" % (
            (i + 1) * 3, t["state_zh"], t["phase"], t["progress"] * 100, t["peers"], t["seeds"], t["uploaded"],
            sm["seeding"], sm["downloading"], sm["pending"], sm["failed"]))
        if t["state"] == "seeding":
            break

    # 6. 移除并删数据
    r = post("/api/remove", {"btih": first["btih"], "delete_data": True})
    print("remove ->", r)
    time.sleep(2)
    s = get("/api/state")
    print("after remove: torrents=%d summary=%s" % (len(s["torrents"]), s["summary"]))
    print("logs tail:")
    for line in s["logs"][-8:]:
        print("   ", line)


if __name__ == "__main__":
    main()
