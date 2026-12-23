"""Synthetic checks kept entirely in memory. No API, persisted results or raw responses."""
import argparse
from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import random
import runpy

HERE = Path(__file__).resolve().parent


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=HERE.parents[2])
    args = parser.parse_args()
    lib = runpy.run_path(str(HERE / "analysis.py"))
    items, plan, previous = lib["prepare"](args.root)
    calls = [dict(index=j["index"], prompt_sha256=j["prompt_sha256"], failures=[]) for j in plan]
    blank = dict(model=previous["model"], ref=previous["ref"], calls=calls)

    def add(a, b):
        obj = deepcopy(blank)
        for r, j in zip(obj["calls"], plan):
            r["misses"] = list(a if j["arm"] == "C" else b)
        return obj

    def summary(obj):
        files = lib["products"](args.root, obj)
        out = json.loads(files["summary.json"])
        assert len(list(csv.DictReader(io.StringIO(files["items.csv"])))) == 96
        assert len(list(csv.DictReader(io.StringIO(files["blocks.csv"])))) == 16
        return out

    assert summary(blank)["paired"]["all_items"]["possible_delta_min"] == -96
    full = list(range(1,7))
    for a, b in [(full, []), ([], full), ([], []), (full, full)]:
        s = summary(add(a, b))
        totals = s["paired"]["all_items"]
        assert totals["delta"] == totals["possible_delta_min"] == totals["possible_delta_max"] == 16*(len(a)-len(b))
        assert s["common"]["C"]["complete_pairs"] == s["common"]["K"]["complete_pairs"] == 48
    first = add([], [])
    for r in first["calls"]:
        r["failures"] = [429, 0]
    broken = first["calls"][0]
    del broken["misses"]
    broken["invalid_chars"] = 5
    del first["calls"][3]["misses"]
    s = summary(first)
    assert s["attempts"]["C"]["attempts"] == 47
    assert s["attempts"]["C"]["recovered"] == 15
    assert s["attempts"]["C"]["invalid"] == s["attempts"]["C"]["failed"] == 1
    assert s["paired"]["all_items"]["shared"] == 84
    assert s["paired"]["all_items"]["possible_delta_max"] == 12
    assert s["paired"]["all_items"]["possible_delta_min"] == 0
    assert s["attempts"]["K"]["attempts"] == 48
    assert s["attempts"]["K"]["retries"] == 32
    broken = add([], [])
    broken["calls"][5]["misses"] = [4]
    assert summary(broken)["tracked"]["C"] == "D"
    assert summary(broken)["tracked"]["K"] == "H"

    rng = random.Random(1467)
    for _ in range(100):
        rows = deepcopy(items)
        for row in rows:
            for arm in "CK":
                row[arm] = rng.choice(["D","H","H","D","invalid","unattempted","failed"])
        for expected in ("H","D",None):
            selected = [r for r in rows if expected is None or expected == r["expected"]]
            check = lib["compare"](selected)
            def extreme(maximize):
                total = 0
                for r in selected:
                    lo, hi = (0,1) if maximize else (1,0)
                    ca = int(r["C"] == r["expected"]) if r["C"] in ("D","H") else lo
                    kb = int(r["K"] == r["expected"]) if r["K"] in ("D","H") else hi
                    total += kb-ca
                return total
            assert check["possible_delta_min"] == extreme(False)
            assert check["possible_delta_max"] == extreme(True)
            assert check["shared"] == sum(check[k] for k in ["a_only","b_only","both_wrong","both_correct"])

    tests = [dict(misses=x) for x in [[False], [True], [0], [7], [1,1], [5,1], ["3"], None, "1"]]
    tests += [dict(failures=x) for x in [False, [False], [200], [399], [600], ["429"], [1.0]]]
    tests += [dict(index=False), dict(index=1), dict(prompt_sha256="1"*64), dict(text="raw"),
              dict(invalid_chars=6), dict(misses=[], extra=None)]
    for update in tests:
        bad = add([], [])
        bad["calls"][0].update(update)
        try:
            lib["decode"](bad, plan, deepcopy(items), previous)
        except (AssertionError, KeyError, ValueError, TypeError):
            continue
        raise AssertionError(update)
    try:
        json.loads('{"x":0,"x":1}', object_pairs_hook=lib["unique"])
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate JSON key")
    print("Synthetic only. Checked 300 missingness bounds,",len(tests)+1,"malformed records and control scenarios.")


if __name__ == "__main__":
    main()
