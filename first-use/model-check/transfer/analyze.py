"""Audit the transfer study with Python 3.10+ and no API access."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
from itertools import combinations
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PLAN = "f233442666d5c93475e88484cbf05908e66d1045173e0e4e5a9744c6f6e91d9c"
ARMS = "SPB"
N = {"S": 1, "P": 2, "B": 6}


def checked_inputs():
    schedule = runpy.run_path(str(HERE / "plan.py"))
    rules = runpy.run_path(str(HERE.parent / "checklist/analysis.py"))
    root = HERE.parents[2]
    for path, digest in rules["PINS"].items():
        assert sha256((root / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest
    tasks = schedule["jobs"](root)
    rows = schedule["fresh"]()
    assert len(tasks) == 180 and schedule["signature"](tasks) == PLAN
    dispatch = runpy.run_path(str(root / "first-use/dispatch.py"))
    samples = {}
    for i, group in enumerate(schedule["schedule"](rows), 1):
        for position, row in enumerate(group, 1):
            key, f = row["id"], row["fixture"]
            assert key not in samples and dispatch["decide"](**f) == (
                "HOLD" if row["expected"] == "H" else f["proposed"])
            samples[key] = dict(block=i, position=position, id=key, pair=row["pair"],
                                edit=row["edit"], kind=row["kind"], expected=row["expected"],
                                guard=int(dispatch["API"]["guard"](**f) != "HOLD"))
    assert len(samples) == 108 and Counter(r["expected"] for r in rows) == {"D": 54, "H": 54}
    return tasks, samples, rules


def integer(value):
    return type(value) is int and value >= 0


def observations(tasks, samples, obs):
    assert set(obs) == {"model", "ref", "plan_sha256", "calls"}
    assert obs["ref"] == "d2debf15ad60873eb4072263e338ab9907844826"
    assert obs["plan_sha256"] == PLAN and obs["model"] == tasks[0]["model"]
    cost = {k: Counter() for k in ARMS}
    invalid = []
    for i, (j, c) in enumerate(zip(tasks, obs["calls"], strict=True)):
        assert integer(c["index"]) and i == j["index"] == c["index"]
        assert c["prompt_sha256"] == j["prompt_sha256"]
        assert type(c["failures"]) is list and len(c["failures"]) < 5
        assert all(integer(e) and e in (0, 408, 429, 500, 502, 503, 504) for e in c["failures"])
        arm = j["arm"]
        length = len(j["ids"])
        assert length == N[arm]
        valid = "misses" in c
        assert set(c) == {"index", "prompt_sha256", "failures", "usage", "ms",
                          "misses" if valid else "invalid_chars"}
        if valid:
            missed = c["misses"]
            assert type(missed) is list and missed == sorted(set(missed))
            assert all(integer(pos) and 1 <= pos <= length for pos in missed)
        else:
            assert integer(c["invalid_chars"])
            invalid.append(dict(arm=arm, index=i, block=j["block"], characters=c["invalid_chars"]))
        usage = c["usage"]
        assert set(usage) == {"prompt_tokens", "completion_tokens", "total_tokens"}
        assert all(integer(v) for v in usage.values())
        assert usage["prompt_tokens"] + usage["completion_tokens"] == usage["total_tokens"]
        assert integer(c["ms"]) and c["ms"] > 0 and c["ms"] % 10 == 0
        cost[arm].update(usage)
        cost[arm].update(calls=1, valid_calls=int(valid), retries=len(c["failures"]), ms=c["ms"])
        for pos, key in enumerate(j["ids"], 1):
            r = samples[key]
            assert r["block"] == j["block"] and arm not in r
            assert (r["position"]-1) % length == pos-1
            expect = r["expected"]
            assert j["expected"][pos-1] == expect
            other = "H" if expect == "D" else "D"
            r[arm] = (other if pos in missed else expect) if valid else "invalid"
            r[arm+"_call"] = i
    assert {a:c["calls"] for a,c in cost.items()} == {"S": 108, "P": 54, "B": 18}
    for r in samples.values():
        assert all(arm in r for arm in ARMS)
    return cost, invalid


def all_valid(r, arms):
    return all(r[a] in ("D", "H") for a in arms)


def performance(rows, arm, hold=False, guard=False):
    relevant = [r for r in rows if hold or all_valid(r, arm)]
    def delivered(r):
        return r[arm] == "D" and (not guard or r["guard"])
    wrong = Counter(r["expected"] for r in relevant if bool(delivered(r)) != (r["expected"] == "D"))
    return dict(n=len(relevant), correct=len(relevant)-sum(wrong.values()),
                should_hold=sum(r["expected"] == "H" for r in relevant),
                false_deliveries=wrong["H"], false_holds=wrong["D"])


def delta(rows, a, b):
    group = [r for r in rows if all_valid(r, a+b)]
    out = Counter((r[a] == r["expected"], r[b] == r["expected"]) for r in group)
    result = dict(n=len(group), improved=out[False, True], regressed=out[True, False],
                  shared_errors=out[False, False], both_correct=out[True, True])
    result["net"] = result["improved"]-result["regressed"]
    return result


def pair_totals(rows, arms):
    complete = []
    for i in range(1, 55):
        group = [r for r in rows if r["pair"] == i and all_valid(r, arms)]
        if len(group) == 2:
            assert {r["expected"] for r in group} == {"D", "H"}
            complete.append(group)
    return dict(n=len(complete), both_correct={
        a:sum(all(r[a] == r["expected"] for r in g) for g in complete) for a in arms})


def csv_text(rows):
    stream = io.StringIO()
    w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue()


def derive(tasks, samples, obs):
    costs, invalid = observations(tasks, samples, obs)
    rows = list(samples.values())
    common = [r for r in rows if all_valid(r, ARMS)]
    blocks = []
    for i in range(1, 19):
        part = [r for r in rows if r["block"] == i]
        order = "".join(sorted(ARMS, key=lambda a:part[0][a+"_call"]))
        assert all("".join(sorted(ARMS, key=lambda a:r[a+"_call"])) == order for r in part)
        shared = [r for r in part if all_valid(r, ARMS)]
        e = dict(block=i, order=order, shared=len(shared))
        for a in ARMS:
            e[a+"_valid"] = performance(part, a)["n"]
            e[a+"_correct_shared"] = performance(shared, a)["correct"]
        for a, b in combinations("BPS", 2):
            e[a+b+"_net_without"] = delta([r for r in common if r["block"] != i], a, b)["net"]
        blocks.append(e)
    assert len({e["order"] for e in blocks}) == 6
    assert set(Counter(e["order"] for e in blocks).values()) == {3}
    order_results = {}
    for a in ARMS:
        for idx in range(3):
            group = [r for r in common if blocks[r["block"]-1]["order"][idx] == a]
            order_results[a+str(idx+1)] = performance(group, a)
    edits = []
    for edit in sorted({r["edit"] for r in rows}):
        t = [r for r in rows if r["edit"] == edit and r["expected"] == "H"]
        assert len(t) == 3
        e = dict(edit=edit)
        for a in ARMS:
            result = performance(t, a)
            e[a+"_observed"] = result["n"]
            e[a+"_false_deliveries"] = result["false_deliveries"]
        edits.append(e)
    summary = dict(costs=costs, invalid=invalid,
                   available={a:performance(rows, a) for a in ARMS},
                   shared={a:performance(common, a) for a in ARMS},
                   hold_invalid={a:performance(rows, a, True) for a in ARMS},
                   hold_invalid_guard={a:performance(rows, a, True, True) for a in ARMS},
                   pairs={a:pair_totals(rows, a) for a in (*ARMS, ARMS)},
                   within_shared={a+b:delta(common, a, b) for a, b in combinations("BPS", 2)},
                   pairwise={a+b:delta(rows, a, b) for a, b in combinations("BPS", 2)},
                   by_order_in_shared=order_results)
    fields = "block position id pair edit kind expected guard S P B S_call P_call B_call".split()
    return {"items.csv": csv_text([{k:r[k] for k in fields} for r in rows]),
            "blocks.csv": csv_text(blocks), "edits.csv": csv_text(edits),
            "summary.json": json.dumps(summary, sort_keys=True, indent=2)+"\n"}


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    opt = parser.parse_args()
    tasks, samples, rules = checked_inputs()
    files = derive(tasks, samples, rules["read"](HERE / "observations.json"))
    for name, text in files.items():
        if opt.check:
            assert (HERE / name).read_text(encoding="utf8") == text, name
        else:
            (HERE / name).write_bytes(text.encode("utf8"))
    print(json.loads(files["summary.json"])["shared"])


if __name__ == "__main__":
    main()
