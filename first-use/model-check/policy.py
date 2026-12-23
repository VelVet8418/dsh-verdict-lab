"""Post-hoc dispatch decisions from derived binary observations. Standard library only."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
D, H, R = "D", "H", "REVIEW"
VALID = (D, H)


def decisions(a, b, rule):
    x, y = (v if v in VALID else H for v in (a, b))
    joint = a in VALID and b in VALID
    conflict = joint and a != b
    agree = a if joint and a == b else R
    both = D if x == y == D else H
    return dict(first=x, reverse=y, both_deliver=both,
                review_conflicts=R if conflict else both,
                review_unresolved=agree,
                resolve_conflicts=rule if conflict else both,
                resolve_unresolved=rule if agree == R else agree,
                first_gate=rule if x == D else H,
                both_gate=rule if both == D else H, rule_only=rule)


def decode(record, ids):
    missing = "failed" if record["failures"] else "pending"
    if "invalid_chars" in record:
        assert "misses" not in record and type(record["invalid_chars"]) is int and record["invalid_chars"] >= 0
        missing = "invalid"
    if "misses" not in record:
        return dict.fromkeys(ids, missing)
    bad = record["misses"]
    assert bad == sorted(set(bad)) and all(type(i) is int and 1 <= i <= len(ids) for i in bad)
    return {k: i not in bad for i,k in enumerate(ids, 1)}


def reconstruct(root):
    src = root / "first-use/model-check"
    fx = runpy.run_path(str(src / "fixtures.py"))
    obs = json.loads((src / "observations.json").read_bytes())
    assert obs["ref"] == fx["REF"] and obs["model"] == fx["MODEL"]
    decide = runpy.run_path(str(root / "first-use/dispatch.py"))["decide"]
    cases = fx["create"]()
    lookup = {r["id"]: r for r in cases}
    jobs = fx["schedule"](cases)
    assert len(cases) == len(lookup) == 96 and len(jobs) == len(obs["calls"]) == 32
    assert Counter(c["expected"] for c in cases) == {D:48,H:48}
    calls = []
    for i, (job, rec) in enumerate(zip(jobs,obs["calls"])):
        assert job["block"] == 1+i//2 and len(job["ids"]) == 6
        assert job["ids"] == jobs[i^1]["ids"][::-1]
        payload = [fx["SYSTEM"],fx["prompt"](root, job, cases),fx["MODEL"],fx["LIMIT"]]
        assert i == rec["index"] and sha256(fx["compact"](payload).encode()).hexdigest() == rec["prompt_sha256"]
        assert set(rec) <= {"index","prompt_sha256","failures","misses","invalid_chars"}
        assert isinstance(rec["failures"],list) and all(type(x) is int and (x==0 or 400<=x<=599) for x in rec["failures"])
        calls.append(decode(rec,job["ids"]))
    rows = []
    for i in range(0,32,2):
        for pos, key in enumerate(jobs[i]["ids"],1):
            c = lookup[key]
            label = c["expected"]
            value = decide(**c["fixture"])
            assert value == (c["fixture"]["proposed"] if label == D else "HOLD")
            rule = H if value == "HOLD" else D
            assert rule == label
            a,b = (r if isinstance(r,str) else label if r else (D if label==H else H)
                   for r in (calls[i][key],calls[i+1][key]))
            tag = ("unavailable" if a not in VALID or b not in VALID else
                   "conflict" if a != b else "agree_correct" if a == label else "agree_wrong")
            rows.append(dict(block=1+i//2, first_pos=pos, reverse_pos=7-pos, id=key, pair=c["pair"],
                             edit=c["edit"], expected=label, raw_first=a, raw_reverse=b,
                             status=tag, **decisions(a,b,rule)))
    assert len(rows) == len({r["id"] for r in rows}) == 96
    return obs,rows


def score(rows, policy):
    cm = Counter((r["expected"],r[policy]) for r in rows)
    assert sum(cm[k,v] for k in VALID for v in (*VALID,R)) == len(rows)
    checks = {"first_gate":sum(r["first"]==D for r in rows),
              "both_gate":sum(r["both_deliver"]==D for r in rows),
              "resolve_conflicts":sum(r["review_conflicts"]==R for r in rows),
              "resolve_unresolved":sum(r["review_unresolved"]==R for r in rows),
              "rule_only":len(rows)}
    return dict(deliver=cm[D,D]+cm[H,D], hold=cm[H,H]+cm[D,H], review=cm[D,R]+cm[H,R],
                false_deliver=cm[H,D], false_hold=cm[D,H],
                review_expected_D=cm[D,R], review_expected_H=cm[H,R],rule_checks=checks.get(policy,0))


def analyze(root):
    obs,rows = reconstruct(root)
    blocks = []
    for i in range(1,17):
        subset = [r for r in rows if r["block"] == i]
        tags = Counter(r["status"] for r in subset)
        orders = {}
        for side in ("first","reverse"):
            key = "raw_"+side
            states = {"valid" if r[key] in VALID else r[key] for r in subset}
            assert len(states) == 1
            orders[side] = states.pop()
            orders[side+"_errors"] = sum(r[key] != r["expected"] for r in subset) if orders[side]=="valid" else ""
        blocks.append(dict(block=i, **orders, conflicts=tags["conflict"], unavailable=tags["unavailable"],
                           agree_wrong=tags["agree_wrong"], agree_correct=tags["agree_correct"]))
    eligible = [b for b in blocks if not b["unavailable"]]
    ranked = sorted((b for b in eligible if b["conflicts"]),key=lambda b:-b["conflicts"])
    tags = Counter(r["status"] for r in rows)
    n = tags["conflict"]
    coverage = {}
    for side in ("first","reverse"):
        coverage[side] = {k:sum(b[side]==k for b in blocks) for k in ("valid","invalid","failed","pending")}
        coverage[side]["fallback_false_hold"] = sum(r["raw_"+side] not in VALID and r["expected"]==D for r in rows)
    policies = decisions(H,H,H).keys()
    shared = [r for r in rows if r["status"]!="unavailable"]
    summary = dict(model=obs["model"],ref=obs["ref"],items=len(rows),blocks=len(blocks),
                   expected_D=48,expected_H=48,coverage=coverage,
                   both_valid_items=len(shared),both_valid_blocks=len(eligible),
                   unavailable_items=tags["unavailable"],agreements_wrong=tags["agree_wrong"],
                   agreements_correct=tags["agree_correct"],conflicts=n,blocks_with_conflicts=len(ranked),
                   top_one_conflicts=sum(b["conflicts"] for b in ranked[:1]),
                   top_two_conflicts=sum(b["conflicts"] for b in ranked[:2]),
                   top_three_conflicts=sum(b["conflicts"] for b in ranked[:3]),
                   expected_D_both_valid=sum(r["expected"]==D for r in shared),
                   expected_H_both_valid=sum(r["expected"]==H for r in shared),
                   all_items={k:score(rows,k) for k in policies},
                   both_valid_only={k:score(shared,k) for k in policies})
    assert summary["all_items"]["review_unresolved"]["review"] == n+tags["unavailable"]
    assert summary["all_items"]["resolve_unresolved"]["false_deliver"] + summary["all_items"]["resolve_unresolved"]["false_hold"] == tags["agree_wrong"]
    comparison = [dict(scope=scope,policy=k,**v) for scope in ("all_items","both_valid_only")
                  for k,v in summary[scope].items()]
    return {"policy.json":json.dumps(summary,indent=2)+"\n", "policy.csv":table(comparison),
            "policy-items.csv":table(rows),"policy-blocks.csv":table(blocks)}


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=HERE.parents[1])
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    for name,text in analyze(args.root).items():
        file = args.out/name
        if args.check:
            assert file.read_text(encoding="utf8")==text, name
        else:
            file.write_bytes(text.encode("utf8"))
        if name=="policy.json":
            print(text,end="")
