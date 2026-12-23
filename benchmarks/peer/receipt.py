"""Export just the elapsed-time evidence of one run-host.mjs directory. Python 3.10+."""
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

PIN = "9e7a0955611d0ce6ad198b8b750cbb90ee1d120b"
RELEASE = "0.3.0-rc.4"
FIRST, AGENT = "first-request", "agent-continuation"
EXCESS, HISTORY, TOOLS, CATALOG, PROFILE = (
    "first-conversation", "request-history", "tool-continuation", "catalog", "profile-continuation"
)
BUDGETS = {FIRST: {EXCESS: 250}, AGENT: {HISTORY: 297, TOOLS: 1125, CATALOG: 1125, PROFILE: 7000}}
WORKERS = {EXCESS: FIRST, HISTORY: AGENT, TOOLS: AGENT, CATALOG: "child-catalog", PROFILE: PROFILE}
WORKLOAD = dict(historyTurns=800, toolsPerHistoricalTurn=4, toolResultChars=2048, requestTurns=40,
                continuationTurns=20, profileTurns=100, toolsPerLiveTurn=8, children=16, childHistoryTurns=80)


def require(ok):
    if not ok:
        raise ValueError("unsupported or inconsistent capture")


def load(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs))
        return result

    return json.loads(path.read_bytes(), object_pairs_hook=unique, parse_constant=lambda _: require(False))


def duration(value):
    require(type(value) in (float, int) and math.isfinite(value) and value >= 0)
    return value


def measure(key, report):
    if key == EXCESS:
        times = report["promptToRequestMs"]
        require(type(times) is list and len(times) == 4)
        first, *later = map(duration, times)
        return dict(firstMs=first, laterMs=median(later), excessMs=first - median(later))
    if key == CATALOG:
        require(report["children"] == 16)
        phases = ("firstMs", "repeatMs")
    else:
        requests, tools = {HISTORY: (40, 0), TOOLS: (40, 160), PROFILE: (200, 800)}[key]
        require(type(report["toolCalls"]) is int and (report["requests"], report["toolCalls"]) == (requests, tools))
        phases = ("bootMs", "turnsMs", "closeMs") if key == PROFILE else ("resumeMs", "turnsMs", "flushMs")
    total = duration(report["totalMs"])
    require(math.isclose(total, sum(duration(report[p]) for p in phases), rel_tol=0, abs_tol=1e-6))
    return {"totalMs": total, **{k: report[k] for k in phases}}


def succeeded(worker):
    code = worker["exitCode"]
    require((code is None or type(code) is int) and type(worker["timedOut"]) is bool)
    require(worker["signal"] is None or type(worker["signal"]) is str)
    return code == 0 and worker["signal"] is None and not worker["timedOut"] and "report" in worker


def group(suite, workers):
    """Keep the fixed order and account for setup workers separately."""
    require(all(type(w) is dict for w in workers))
    groups = {key: [] for key in BUDGETS[suite]}
    if suite == AGENT:
        for index, seed in enumerate((AGENT, "child-catalog")):
            if index == len(workers):
                return groups
            worker = workers[index]
            require(worker["mode"] == "seed" and worker["worker"] == seed + ".worker.js")
            if not succeeded(worker):
                require(len(workers) == index + 1)
                return groups
            require(worker["report"]["seeded"] is True)
        workers = workers[2:]
    for worker in workers:
        key = worker.get("mode", EXCESS)
        require(key in groups and worker["worker"] == WORKERS[key] + ".worker.js")
        groups[key].append(worker)
    require(workers == [w for group in groups.values() for w in group])
    return groups


def by_key(suite, records):
    require(type(records) is list)
    allowed = {f"{suite}/{key}": key for key in BUDGETS[suite]}
    index = {allowed[r["benchmark"]]: r for r in records}
    require(len(index) == len(records))
    return index


def metric(key, budget, workers, payload, score, present):
    require(len(workers) <= 5)
    failures = [i for i, worker in enumerate(workers, 1) if not succeeded(worker)]
    require(not failures or failures == [len(workers)])
    failed = failures[0] if failures else None
    reports = [measure(key, w["report"]) for w in workers if succeeded(w)]
    field = "excessMs" if key == EXCESS else "totalMs"
    values = [r[field] for r in reports]
    rest = list(range(len(workers) + 1, 6))
    result = dict(budgetMs=budget, samplesMs=values, medianMs=None, status="MISSING", failedSample=failed,
                  unattempted=rest if present else [], unknown=[] if present else rest)
    if not present:
        return result
    if len(values) < 5:
        require(payload is None and score is None)
        return result
    middle = median(values)
    if score is not None:
        require(score["kind"] == "time" and score["metric"] == field and score["budgetMs"] == budget)
        require(type(score["ms"]) in (int, float) and score["ms"] == middle)
    if payload is not None:
        require(payload["budgetMs"] == budget and type(payload["samples"]) is list)
        if key == EXCESS:
            require(payload["conversations"] == 4 and payload["samples"] == reports)
            require(payload["medianMs"] == {k[:-2]: median(r[k] for r in reports) for k in reports[0]})
        else:
            require(payload["workload"] == WORKLOAD)
            require([measure(key, sample) for sample in payload["samples"]] == reports)
            require(payload["totalMs"] == dict(min=min(values), median=middle, max=max(values)))
    if payload is not None and score is not None:
        result.update(medianMs=middle, status="OVER" if middle > budget else "OK")
    return result


def receipt(folder):
    raw = load(folder / "results.json")
    runtime = raw["runtime"]
    require(raw["commit"] == PIN and raw["releaseVersion"] == RELEASE)
    platform, arch = runtime["platform"], runtime["arch"]
    require((platform == "win32" and arch in ("x64", "arm64", "ia32")) or
            (platform == "linux" and arch == "x64"))
    require(re.fullmatch(r"v24\.[0-9]{1,3}\.[0-9]{1,3}", runtime["node"]))
    suites = set(BUDGETS)
    if platform == "linux":
        suites.add("session-open")
    require(type(raw["runs"]) is list and 1 <= len(raw["runs"]) <= 2 * len(suites))
    runs = []
    seen = set()
    retry = None
    for entry in raw["runs"]:
        suite, attempt = entry["suite"], entry["attempt"]
        require(suite in suites and type(attempt) is int and attempt in (1, 2))
        if attempt == 1:
            require(suite not in seen)
            seen.add(suite)
        else:
            require(retry == suite)
        code = entry["exitCode"]
        require(code is None or type(code) is int)
        exit_code = code if code in (0, 1) and entry["signal"] is None else None
        retry = suite if attempt == 1 and exit_code != 0 else None
        # Check manifest order but never open session-open details or copy its scores.
        if suite == "session-open":
            continue
        count = entry["workers"]
        require(type(count) is int and 0 <= count <= (5 if suite == FIRST else 22))
        scores = by_key(suite, entry["results"])
        path = folder / f"{suite}-{attempt}.json"
        try:
            detail = load(path)
            require(type(detail) is dict)
        except FileNotFoundError:
            detail = None
        if detail is None:
            groups = {key: [] for key in BUDGETS[suite]}
            payloads = {}
        else:
            require(type(detail["workers"]) is list and len(detail["workers"]) == count)
            groups = group(suite, detail["workers"])
            payloads = by_key(suite, detail["payloads"])
        metrics = {k: metric(k, budget, groups[k], payloads.get(k), scores.get(k), detail is not None)
                   for k, budget in BUDGETS[suite].items()}
        if exit_code == 0 and detail is not None:
            require(all(m["status"] != "OVER" and len(m["samplesMs"]) == 5 for m in metrics.values()))
        runs.append(dict(suite=suite, attempt=attempt, exit=exit_code, workers=count,
                         detail="absent" if detail is None else "present", metrics=metrics))
    require(runs)
    return dict(schema="dsh-peer-v1", commit=PIN, releaseVersion=RELEASE, platform=platform,
                arch=arch, node=runtime["node"], runs=runs)


def main(args):
    if args in (["-h"], ["--help"]):
        print("Usage: receipt.py RUN_DIRECTORY [-o NEW_FILE]")
        return 0
    if len(args) != 1 and not (len(args) == 3 and args[1] == "-o"):
        print("Usage: receipt.py RUN_DIRECTORY [-o NEW_FILE]", file=sys.stderr)
        return 2
    try:
        data = receipt(Path(args[0]))
        encoded = json.dumps(data, indent=2, allow_nan=False) + "\n"
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        print("Cannot verify capture. Check results.json, benchmark version and worker records.", file=sys.stderr)
        return 2
    if len(args) == 1:
        sys.stdout.write(encoded)
    else:
        try:
            with Path(args[2]).open("x", encoding="utf-8", newline="\n") as output:
                output.write(encoded)
        except (ValueError, OSError):
            print("Cannot create receipt. Choose a new writable file.", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
