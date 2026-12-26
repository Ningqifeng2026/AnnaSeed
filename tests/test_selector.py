"""selector 单元自测：读 tests/fixtures/swarm_triage.sample.json（真实数据的 1/8 确定性抽样）验证 5 种方案。"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from selector import _slim, recommend, DataStore  # noqa: E402

t0 = time.time()
raw = json.load(open(os.path.join(HERE, "fixtures", "swarm_triage.sample.json"), "rb"))
rows = [_slim(r) for r in raw["rows"]]
print("rows:", len(rows), "parse+load: %.2fs" % (time.time() - t0))

for strat in ("mixed-rescue", "danger-first", "anna-formula", "smallest-first", "biggest-impact"):
    for scope in ("critical", "need"):
        t = time.time()
        picked, used = recommend(rows, 5.0, strat, scope)
        dangers = {}
        for p in picked:
            dangers[p["danger"]] = dangers.get(p["danger"], 0) + 1
        assert used <= 5.0 + 1e-9, (strat, used)
        assert all(p["danger"] in ("critical", "endangered") for p in picked), strat
        assert all(not p["obsolete"] and not p["meta"] for p in picked)
        print("%-14s %-9s -> %3d 个, %.2f GB, %s  (%.0fms)" % (strat, scope, len(picked), used, dangers, (time.time() - t) * 1000))

# 混合推荐应该是濒危和勉强交替出现
picked, used = recommend(rows, 5.0, "mixed-rescue", "need")
print("mixed 前 12 个等级:", [p["danger"] for p in picked[:12]])

# 1TB budget smallest-first critical
picked, used = recommend(rows, 1024.0, "smallest-first", "critical")
print("1TB smallest-first critical -> %d 个, %.1f GB" % (len(picked), used))

# exclude 生效
ex = {p["btih"] for p in picked[:5]}
picked2, _ = recommend(rows, 5.0, "smallest-first", "critical", exclude=ex)
assert not (ex & {p["btih"] for p in picked2})
print("exclude ok")
print("ALL OK")
