"""Rebuild paired decisions from blinded block and single-item API observations."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PLAN = "0d582b938bf66a360a3abdc080ff6f42904c45e63252382c51b610949269292a"


def record(rows, arm, gate=False, hold=False):
    use = [r for r in rows if hold or r[arm] != "invalid"]
    def deliver(r):
        return r[arm] == "D" and (r["guard"] or not gate)
    miss = Counter(r["expected"] for r in use if deliver(r) != (r["expected"] == "D"))
    return dict(n=len(use), correct=len(use)-sum(miss.values()), false_deliveries=miss["H"],
                false_holds=miss["D"], expected_deliveries=sum(r["expected"] == "D" for r in use))


def compare(rows, a, b):
    both = [r for r in rows if "invalid" not in (r[a], r[b])]
    outcomes = Counter((r[a] == r["expected"], r[b] == r["expected"]) for r in both)
    result = {"n": len(both), a: record(both, a), b: record(both, b),
              "improved": outcomes[False, True], "regressed": outcomes[True, False],
              "both_wrong": outcomes[False, False], "both_correct": outcomes[True, True]}
    delta = result[b]["correct"] - result[a]["correct"]
    assert delta == result["improved"] - result["regressed"]
    result["net"] = delta
    return result


def csv_text(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def read_raw():
    suite = runpy.run_path(str(HERE.parent / "checklist/analysis.py"))
    plan = runpy.run_path(str(HERE / "plan.py"))
    jobs = plan["jobs"](HERE.parents[2])
    assert plan["signature"](jobs) == PLAN
    obs = suite["read"](HERE / "observations.json")
    assert set(obs) == {"model", "ref", "calls", "plan_sha256"}
    assert obs["plan_sha256"] == PLAN and obs["model"] == jobs[0]["model"]
    assert obs["ref"] == "d2debf15ad60873eb4072263e338ab9907844826"
    for path, pin in suite["PINS"].items():
        assert sha256((HERE.parents[2] / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == pin
    previous = runpy.run_path(str(HERE.parent / "checklist/four.py"))
    items = HERE.parent / "checklist/items.csv"
    assert sha256(items.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == previous["PIN"]
    table = previous["table"](items)
    rows = {}
    fixtures = runpy.run_path(str(HERE.parent / "fixtures.py"))["create"]()
    inputs = {r["id"]: r["fixture"] for r in fixtures}
    logic = runpy.run_path(str(HERE.parents[1] / "dispatch.py"))
    for r in table:
        key = r["id"]
        row = {k: r[k] for k in ("id", "pair", "edit", "expected", "K")}
        row.update(block=int(r["block"]), position=int(r["position"]),
                   guard=int(logic["API"]["guard"](**inputs[key]) != "HOLD"))
        rows[key] = row
    assert len(rows) == len(table) == 96
    costs = {"S": Counter(), "B": Counter()}
    for j, call in zip(jobs, obs["calls"], strict=True):
        assert set(call) in ({"index", "prompt_sha256", "failures", "usage", "ms", answer}
                             for answer in ("misses", "invalid_chars"))
        assert type(call["index"]) is int and call["index"] == j["index"]
        assert call["prompt_sha256"] == j["prompt_sha256"]
        assert all(type(x) is int and x in (0, 408, 429, 500, 502, 503, 504) for x in call["failures"])
        assert len(call["failures"]) < 5
        usage = call["usage"]
        assert set(usage) == {"prompt_tokens", "completion_tokens", "total_tokens"}
        assert all(type(v) is int and v >= 0 for v in usage.values())
        assert usage["prompt_tokens"] + usage["completion_tokens"] == usage["total_tokens"]
        assert type(call["ms"]) is int and call["ms"] > 0
        valid = "misses" in call
        if valid:
            missed = call["misses"]
            assert missed == sorted(set(missed))
            assert all(type(x) is int and 1 <= x <= len(j["ids"]) for x in missed)
        else:
            assert type(call["invalid_chars"]) is int and call["invalid_chars"] >= 0
        arm = j["arm"]
        costs[arm].update(usage)
        costs[arm].update(calls=1, valid_calls=int(valid), retries=len(call["failures"]), ms=call["ms"])
        for pos, key in enumerate(j["ids"], 1):
            row = rows[key]
            y = row["expected"]
            assert y == j["expected"][pos-1] and row["block"] == j["block"] and arm not in row
            if arm == "B":
                assert row["position"] == pos and len(j["ids"]) == 6
            else:
                assert len(j["ids"]) == 1
            row[arm] = ("DH"[y == "D"] if pos in missed else y) if valid else "invalid"
            row[arm+"_call"] = j["index"]
    return list(rows.values()), costs


def compute():
    rows, costs = read_raw()
    primary = compare(rows, "B", "S")
    assert sum(c["calls"] for c in costs.values()) == 112
    by_block = []
    for i in range(1, 17):
        group = [r for r in rows if r["block"] == i]
        assert len(group) == len({r["pair"] for r in group}) == 6
        assert sum(r["S_call"] < r["B_call"] for r in group) in (0, 6)
        first = "S" if group[0]["S_call"] < group[0]["B_call"] else "B"
        a = compare(group, "B", "S")
        drop = compare([r for r in rows if r["block"] != i], "B", "S")
        by_block.append(dict(block=i, first=first, shared=a["n"], B=a["B"]["correct"],
                             S=a["S"]["correct"], improved=a["improved"], regressed=a["regressed"],
                             net=a["net"], leave_out_n=drop["n"], leave_out_net=drop["net"]))
    assert sum(x["first"] == "B" for x in by_block) == 8
    assert sum(x["net"] for x in by_block) == primary["net"]
    pairs = {}
    for arm in ("B", "S", "K"):
        together = [[r for r in rows if int(r["pair"]) == p] for p in range(1, 49)]
        assert all(len(t) == 2 and {r["expected"] for r in t} == {"H", "D"} for t in together)
        ok = [t for t in together if all(r[arm] != "invalid" for r in t)]
        both = [t for t in together if all("invalid" not in (r["B"], r["S"]) for r in t)]
        def passed(t):
            return all(r[arm] == r["expected"] for r in t)
        pairs[arm] = dict(complete=len(ok), both_right=sum(map(passed, ok)), shared=len(both),
                          shared_both_right=sum(map(passed, both)))
    results = dict(costs=costs, available={a:record(rows, a) for a in ("B", "S")},
                   primary_B_to_S=primary, old_K_to_new_B=compare(rows, "K", "B"),
                   old_K_to_new_S=compare(rows, "K", "S"), pairs=pairs,
                   hold_invalid={a:record(rows, a, hold=True) for a in ("B", "S")},
                   hold_invalid_and_guard={a:record(rows, a, True, True) for a in ("B", "S")},
                   by_first={a:compare([r for r in rows if by_block[r["block"]-1]["first"] == a],
                                       "B", "S") for a in ("B", "S")})
    fields = "block position id pair edit expected K B S guard B_call S_call".split()
    fixed = [{k: r[k] for k in fields} for r in rows]
    return {"summary.json": json.dumps(results, sort_keys=True, indent=2)+"\n",
            "items.csv": csv_text(fixed), "blocks.csv": csv_text(by_block)}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = compute()
    for name, text in files.items():
        if args.check:
            assert (HERE / name).read_text(encoding="utf8") == text, name
        else:
            (HERE / name).write_bytes(text.encode("utf8"))
    print(json.loads(files["summary.json"])["primary_B_to_S"])
