"""选种器离线回归测试：python tests/test_selector.py。"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from selector import _slim, recommend  # noqa: E402


def main():
    t0 = time.time()
    with open(os.path.join(HERE, "fixtures", "swarm_triage.sample.json"), "rb") as f:
        raw = json.load(f)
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
            print("%-14s %-9s -> %3d, %.2f GB, %s  (%.0fms)" % (strat, scope, len(picked), used, dangers, (time.time() - t) * 1000))

    picked, used = recommend(rows, 5.0, "mixed-rescue", "need")
    print("mixed first 12 danger levels:", [p["danger"] for p in picked[:12]])
    picked, used = recommend(rows, 1024.0, "smallest-first", "critical")
    print("1TB smallest-first critical -> %d, %.1f GB" % (len(picked), used))
    ex = {p["btih"] for p in picked[:5]}
    picked2, _ = recommend(rows, 5.0, "smallest-first", "critical", exclude=ex)
    assert not (ex & {p["btih"] for p in picked2})
    print("exclude ok")
    print("ALL OK")


if __name__ == "__main__":
    main()
