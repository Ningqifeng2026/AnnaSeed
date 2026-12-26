"""救治统计逻辑自测（不联网、不动真实端口）：临时数据目录 + 伪造做种者数变化。"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from app import App  # noqa: E402

src = os.path.join(HERE, "fixtures", "swarm_triage.sample.json")
tmp = tempfile.mkdtemp(prefix="annaseed_rescue_")
os.makedirs(os.path.join(tmp, "cache"), exist_ok=True)
if os.path.exists(src):
    shutil.copy(src, os.path.join(tmp, "cache", "swarm_triage.json"))
else:
    raise SystemExit("need tests/fixtures/swarm_triage.sample.json for this test")

app = App(data_dir=tmp, listen_port=6941)
assert app.data.rows, "no data loaded"

crit = next(r for r in app.data.rows if r["danger"] == "critical" and not r["meta"] and not r["obsolete"] and r["magnet"])
print("test torrent:", crit["name"][:60], "| seeders:", crit["seeders"], "| size:", crit["size"])

# 1) 直接塞一条任务记录（模拟用户加入）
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
print("step1 ok: 没变化时不计入救治")

# 2) 做种者 2 → 3，critical → endangered：应记 “脱离危险档”，不算“救活”
crit["seeders"] = 3
crit["danger"] = "endangered"
app.on_data_loaded()
s = app.snapshot()
assert s["summary"]["improved"] == 1 and s["summary"]["rescued"] == 0, s["summary"]
assert rec["improved"] and not rec["rescued"]
assert s["healed"][0]["btih"] == crit["btih"] and s["healed"][0]["rescued"] is False
print("step2 ok: 2→3 记“脱离危险档”")

# 3) 做种者 3 → 6，endangered → healthy：应记 “已救活”
crit["seeders"] = 6
crit["danger"] = "healthy"
app.on_data_loaded()
s = app.snapshot()
assert s["summary"]["rescued"] == 1 and s["summary"]["improved"] == 1, s["summary"]
assert rec["rescued"] is True and s["healed"][0]["rescued"] is True
assert s["summary"]["rescued_gb"] == round(rec["size"], 2)
print("step3 ok: 3→6 记“已救活”，healed 列表第一条为 rescued")

# 4) 数据刷新后做种者回落：已记录的结果不应被撤销
crit["seeders"] = 2
crit["danger"] = "critical"
app.on_data_loaded()
s = app.snapshot()
assert s["summary"]["rescued"] == 1 and rec["rescued"] is True
print("step4 ok: 回落不撤销已得标记")

# 5) 初始就是 healthy 的种子不参与计数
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
print("step5 ok: 本来就健康的种子不计入")

app.shutdown()
shutil.rmtree(tmp, ignore_errors=True)
print("ALL OK")
