"""Equal-weight finite experiment. Only the 270 declared, synthetic two-visit plans."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout, redirect_stderr
from itertools import product
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from io import StringIO
import argparse
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
CAPS = (7999, 8000, 8001)
FIRST = (7999, 8000, 8001)
SECOND = (None, 0, 1, 2, 100)
STARTS = ("10:30", "10:59", "11:00", "11:01", "13:00", None)
CASES = list(product(CAPS, FIRST, SECOND, STARTS))
LABELS = {"VIOLATED": "V", "UNDECIDABLE": "U", "SATISFIED": "S"}
RULESET = "d29fadd280c96a7f52c5bab3228fd6766271bde499f45c5e3a9431713f34538f"
SIGNALS = {
    "exit": ("exit",),
    "externalBudget": ("exit", "external"),
    "counts": ("exit", "nS", "nV", "nU"),
    "exitAndBudget": ("exit", "budget"),
    "exitAndTime": ("exit", "time"),
    "both": ("budget", "time"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def price(cents):
    return {"amount": f"{cents // 100}.{cents % 100:02}", "currency": "CNY"}


def plan_for(case):
    cap, first, second, start = case
    a = dict(poi_name="纸艺展台", day=1, start="09:00", end="11:00", cost=price(first))
    b = dict(poi_name="雕版展台", day=1, end="15:00")
    if second is not None:
        b["cost"] = price(second)
    if start is not None:
        b["start"] = start
    return dict(days=1, budget=price(cap), activities=[a, b])


def expected(case):
    """Integer cents and half-open time intervals, independent of TripVerify."""
    cap, first, second, start = case
    known = first + (0 if second is None else second)
    budget = "V" if known > cap else ("U" if second is None else "S")
    timing = "U" if start is None else ("V" if start < "11:00" else "S")
    return budget, timing, "U"


def run_cli(path, child):
    args = ["verify", path.name if child else str(path), "--format", "json"]
    if child:
        p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-m", "tripverify.cli", *args],
                           cwd=path.parent, timeout=90, capture_output=True, encoding="utf-8")
        code, out, err = p.returncode, p.stdout, p.stderr
    else:
        from tripverify.cli import main
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(args)
        out, err = stdout.getvalue(), stderr.getvalue()
    require(type(code) is int and code in (0, 1) and not err, "CLI did not return a usable report")
    return code, json.loads(out)


def project(case, code, report):
    rows = report["verdicts"]
    states = {r["constraint_id"]: r["state"] for r in rows}
    require(len(rows) == len(states) == 6 and report["plan_id"] == "plan", "missing, duplicate or unrelated rows")
    require(report["aggregation"]["run_valid"] is True and report["lost_fields"] == [], "invalid run")
    require(report["ruleset_sha256"] == RULESET, "rule set changed")
    require(type(report["exit_code"]) is int and report["exit_code"] == code == int("VIOLATED" in states.values()),
            "exit code is inconsistent")
    observed = tuple(LABELS[states[k]] for k in ("budget_total", "temporal_consistency", "transit_feasibility"))
    require(observed == expected(case), f"disagreement at {case}: {observed} vs {expected(case)}")
    require(states["budget_conformance"] == "NOT_APPLICABLE" and states["opening_hours"] == "UNDECIDABLE"
            and states["logical_consistency"] == ("UNDECIDABLE" if case[-1] is None else "SATISFIED"), "other states changed")
    return make_row(case, *observed)


def make_row(case, budget, timing, transit):
    all_states = [budget, timing, transit, "U", "U" if case[-1] is None else "S"]
    return dict(inputs=list(case), exit=int("V" in all_states), budget=budget, time=timing, transit=transit,
                nS=all_states.count("S"), nV=all_states.count("V"), nU=all_states.count("U"), external="N")


def ceiling(rows, fields):
    """An oracle gets the largest class in each indistinguishable group, even with hindsight."""
    partitions = defaultdict(Counter)
    for row in rows:
        signal = tuple(row[f] for f in fields)
        target = row["budget"] + row["time"]
        partitions[signal][target] += 1
    hits = sum(max(counts.values()) for counts in partitions.values())
    return {"fields": list(fields), "best": hits, "unavoidable": len(rows) - hits,
            "groups": [{"when": list(key), "counts": dict(sorted(counts.items()))}
                       for key, counts in sorted(partitions.items())]}


def summary(rows):
    return {"format": 1, "tripverify": "0.3.0", "ruleset": RULESET, "cases": len(rows),
            "target": ["budget_total", "temporal_consistency"], "inputs": ["capFen", "firstFen", "secondFen", "secondStart"],
            "pairs": dict(sorted(Counter(r["budget"] + r["time"] for r in rows).items())),
            "bounds": {name: ceiling(rows, fields) for name, fields in SIGNALS.items()}, "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="execute the installed TripVerify 0.3.0 CLI")
    parser.add_argument("--save", type=Path, help="new output file, only with --run")
    args = parser.parse_args()
    if args.save and not args.run:
        parser.error("--save needs --run")
    saved = ROOT / "records/grid.json"
    if not args.run:
        observed = json.loads(saved.read_text(encoding="utf-8"))
        data = summary([make_row(case, *expected(case)) for case in CASES])
        require(json.dumps(observed, sort_keys=True) == json.dumps(data, sort_keys=True), "archive or independent rules differ")
        print("Saved grid checked against independent rules. No CLI invoked.")
    else:
        require(sys.version_info >= (3, 12) and version("tripverify") == "0.3.0", "expected tripverify 0.3.0 / Python 3.12+")
        records, seen = [], set()
        with TemporaryDirectory(dir=ROOT) as folder:
            path = Path(folder) / "plan.json"
            for case in CASES:
                path.write_text(json.dumps(plan_for(case), ensure_ascii=False), encoding="utf-8")
                code, report = run_cli(path, False)
                records.append(project(case, code, report))
                pair = expected(case)[:2]
                if pair not in seen:
                    require((code, report) == run_cli(path, True), "subprocess differs")
                    seen.add(pair)
        require(len(seen) == 9, "not all nine label pairs covered")
        print(f"Real CLI entry point × {len(records)}, matched three constraints per case. Separate subprocess checks × {len(seen)}.")
        data = summary(records)
        if args.save:
            with args.save.open("x", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, separators=(",", ":"))
                stream.write("\n")
        else:
            require(data == json.loads(saved.read_text(encoding="utf-8")), "new run differs from archive")
    print("Budget/time pairs", data["pairs"])
    for key, record in data["bounds"].items():
        print(f"{key:16} best {record['best']}/{len(CASES)}   unavoidable {record['unavoidable']}")


if __name__ == "__main__":
    main()
