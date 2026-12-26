"""救活统计离线回归测试：python tests/test_rescue.py。"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from app import App  # noqa: E402


def main():
    src = os.path.join(HERE, "fixtures", "swarm_triage.sample.json")
    tmp = tempfile.mkdtemp(prefix="annaseed_rescue_")
    os.makedirs(os.path.join(tmp, "cache"), exist_ok=True)
    if os.path.exists(src):
        shutil.copy(src, os.path.join(tmp, "cache", "swarm_triage.json"))
    else:
        raise SystemExit("need tests/fixtures/swarm_triage.sample.json for this test")

    app = App(data_dir=tmp, listen_port=6941)
    try:
        assert app.data.rows, "no data loaded"
        crit = next(r for r in app.data.rows if r["danger"] == "critical" and not r["meta"] and not r["obsolete"] and r["magnet"])
        print("test torrent:", crit["name"][:60], "| seeders:", crit["seeders"], "| size:", crit["size"])

        app.settings["consent"] = True
        rec = {
            "btih": crit["btih"], "name": crit["name"], "size": crit["size"], "danger": "critical",
            "group": crit["group"], "source": crit["source"], "aa": crit["aa"], "magnet": crit["magnet"],
            "save_path": os.path.join(tmp, "dl"), "phase": "pending", "added_at": 1.0, "activated_at": 0.0, "reason": "",
            "seeders_at_add": 2, "seeders_now": 2, "danger_now": "critical", "improved": False, "rescued": False,
        }
        app.state["torrents"][crit["btih"]] = rec
        app.on_data_loaded()
        s = app.snapshot()
        assert s["summary"]["improved"] == 0 and s["summary"]["rescued"] == 0 and not s["healed"], s["summary"]
        print("step1 ok: no change does not count")

        crit["seeders"] = 3
        crit["danger"] = "endangered"
        app.on_data_loaded()
        s = app.snapshot()
        assert s["summary"]["improved"] == 1 and s["summary"]["rescued"] == 0, s["summary"]
        assert rec["improved"] and not rec["rescued"]
        assert s["healed"][0]["btih"] == crit["btih"] and s["healed"][0]["rescued"] is False
        print("step2 ok: 2->3 counts as improved")

        crit["seeders"] = 6
        crit["danger"] = "healthy"
        app.on_data_loaded()
        s = app.snapshot()
        assert s["summary"]["rescued"] == 1 and s["summary"]["improved"] == 1, s["summary"]
        assert rec["rescued"] is True and s["healed"][0]["rescued"] is True
        assert s["summary"]["rescued_gb"] == round(rec["size"], 2)
        print("step3 ok: 3->6 counts as rescued")

        crit["seeders"] = 2
        crit["danger"] = "critical"
        app.on_data_loaded()
        s = app.snapshot()
        assert s["summary"]["rescued"] == 1 and rec["rescued"] is True
        print("step4 ok: rescue flag is sticky")

        h = next(r for r in app.data.rows if r["danger"] == "healthy" and not r["meta"] and not r["obsolete"] and r["magnet"])
        app.state["torrents"][h["btih"]] = {
            "btih": h["btih"], "name": h["name"], "size": h["size"], "danger": "healthy", "group": h["group"],
            "source": h["source"], "aa": h["aa"], "magnet": h["magnet"], "save_path": tmp, "phase": "pending",
            "added_at": 2.0, "activated_at": 0.0, "reason": "", "seeders_at_add": h["seeders"],
            "seeders_now": h["seeders"], "danger_now": "healthy", "improved": False, "rescued": False,
        }
        app.on_data_loaded()
        s = app.snapshot()
        assert s["summary"]["rescued"] == 1 and s["summary"]["improved"] == 1, s["summary"]
        print("step5 ok: initially healthy torrent does not count")
    finally:
        app.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
