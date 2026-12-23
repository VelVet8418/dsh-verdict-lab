"""Rebuild the synthetic schedule, verify the program labels and score observations."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
fx = runpy.run_path(str(HERE / "fixtures.py"))
SIZE = 6


def digest(data):
    return hashlib.sha256(fx["compact"](data).encode("utf8")).hexdigest()


def design(root):
    cases = fx["create"]()
    jobs = fx["schedule"](cases)
    items = {row["id"]: row for row in cases}
    assert len(cases) == len(items) == 96 and len(jobs) == 32
    dispatch = runpy.run_path(str(root / "first-use/dispatch.py"))
    assert Counter(c["edit"] for c in cases) == {e: 6 for e in fx["EDITS"]}
    for n in range(48):
        a,b = cases[2*n:2*n+2]
        assert n+1 == a["pair"] == b["pair"] and a["edit"] == b["edit"]
        assert a["expected"] == "D" and b["expected"] == "H"
        left,right = a["fixture"],b["fixture"]
        # JSON serialization distinguishes false from 0 and true from 1.
        changes = int(left["proposed"] != right["proposed"])
        assert left["row"].keys() == right["row"].keys()
        changes += sum(fx["compact"](v) != fx["compact"](right["row"][k])
                       for k,v in left["row"].items())
        assert changes == 1
        for case in (a,b):
            value = dispatch["decide"](**case["fixture"])
            assert value == ("HOLD" if case is b else left["proposed"])
    for parity in (0,1):
        assert sorted(i for j in jobs[parity::2] for i in j["ids"]) == sorted(items)
    hashes = []
    for i, job in enumerate(jobs):
        assert job["ids"] == jobs[i^1]["ids"][::-1]
        assert job["block"] == 1+i//2 and len(set(items[k]["pair"] for k in job["ids"])) == SIZE
        prompt = fx["prompt"](root, job, cases)
        hashes.append(digest([fx["SYSTEM"], prompt, fx["MODEL"], fx["LIMIT"]]))
    assert len(set(hashes)) == 32
    return items,jobs,hashes


def counts(items, valid):
    pairs = {v["pair"] for v in items.values()}
    complete = both = 0
    for p in pairs:
        keys = [k for k,v in items.items() if v["pair"] == p]
        assert len(keys) == 2
        if all(k in valid for k in keys):
            complete += 1
            both += int(all(valid[k] for k in keys))
    d = [valid[k] for k,v in items.items() if k in valid and v["expected"] == "D"]
    h = [valid[k] for k,v in items.items() if k in valid and v["expected"] == "H"]
    return dict(planned=len(items), valid=len(d)+len(h), hits=sum(d)+sum(h),
                holds_valid=len(h), false_deliver=h.count(False),
                delivers_valid=len(d), false_hold=d.count(False),
                pairs=len(pairs), complete_pairs=complete, both_correct=both)


def summarize(items, jobs, hashes, obs):
    assert set(obs) == {"model", "ref", "calls"}
    assert obs["model"] == fx["MODEL"] and obs["ref"] == fx["REF"]
    assert len(obs["calls"]) == len(jobs)
    rounds = {}
    edits = []
    valid_runs = []
    for parity, label in enumerate(("first","reverse")):
        valid = {}
        valid_runs.append(valid)
        failures = Counter()
        ok = bad = exact = waiting = failed = recovered = 0
        errors = [0] * 7
        for i in range(parity,32,2):
            rec = obs["calls"][i]
            assert rec["index"] == i and rec["prompt_sha256"] == hashes[i]
            history = rec["failures"]
            assert all(type(v) is int and (v == 0 or 400 <= v <= 599) for v in history)
            failures.update(history)
            fields = {"index", "prompt_sha256", "failures"}
            if "misses" in rec:
                assert set(rec) == fields | {"misses"}
                misses = rec["misses"]
                assert all(type(x) is int and 1 <= x <= SIZE for x in misses)
                assert misses == sorted(set(misses))
                ok += 1
                exact += int(not misses)
                errors[len(misses)] += 1
                for pos, key in enumerate(jobs[i]["ids"], 1):
                    assert key not in valid
                    valid[key] = pos not in misses
            elif "invalid_chars" in rec:
                assert set(rec) == fields | {"invalid_chars"}
                assert type(rec["invalid_chars"]) is int and rec["invalid_chars"] >= 0
                bad += 1
            else:
                assert set(rec) == fields
                if history:
                    failed += 1
                else:
                    waiting += 1
                continue
            recovered += int(bool(history))
        attempted = 16-waiting
        attempts = ok+bad+sum(failures.values())
        rounds[label] = dict(**counts(items, valid), planned_blocks=16, valid_blocks=ok, exact_blocks=exact,
                             blocks_by_error_count=errors, invalid_blocks=bad, failed_blocks=failed, unattempted_blocks=waiting,
                             attempts=attempts, retries=attempts-attempted, recovered_blocks=recovered,
                             failed_attempts=sum(failures.values()), status_counts=dict(sorted(failures.items())))
        assert ok+bad+failed+waiting == 16 and len(valid) == SIZE*ok
        for edit in fx["EDITS"]:
            subset = {k:v for k,v in items.items() if v["edit"] == edit}
            edits.append(dict(order=label, edit=edit, **counts(subset,valid)))
    first, reverse = valid_runs
    shared = first.keys() & reverse.keys()
    same_right = sum(first[k] and reverse[k] for k in shared)
    same_wrong = sum(not first[k] and not reverse[k] for k in shared)
    order = dict(both_valid=len(shared), agree=same_right+same_wrong,
                 both_correct=same_right, both_wrong=same_wrong,
                 first_only_correct=sum(first[k] and not reverse[k] for k in shared),
                 reverse_only_correct=sum(not first[k] and reverse[k] for k in shared))
    return dict(**rounds, comparison=order), edits


def products(root, obs):
    summary, edits = summarize(*design(root), obs)
    table = io.StringIO()
    writer = csv.DictWriter(table, fieldnames=edits[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(edits)
    return {"summary.json": json.dumps(summary, indent=2)+"\n", "by-edit.csv": table.getvalue()}


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=HERE.parents[1])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = products(args.root, json.loads((HERE/"observations.json").read_bytes()))
    for filename, text in data.items():
        if args.check:
            assert text == (HERE/filename).read_text(encoding="utf8"), filename
        else:
            (HERE/filename).write_bytes(text.encode("utf8"))
    print(data["summary.json"], end="")


if __name__ == "__main__":
    main()
