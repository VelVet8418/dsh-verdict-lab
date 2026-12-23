"""Recompute the December 20–22 Windows captures. Requires Python 3.10+, no network."""
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import median

BASE = Path(__file__).resolve().parent
RESEARCH = BASE.parent / "research"
PIN = "9e7a0955611d0ce6ad198b8b750cbb90ee1d120b"
VERSION = "0.3.0-rc.4"
FIRST, HISTORY, TOOL = "first-conversation", "request-history", "tool-continuation"
CATALOG, PROFILE = "catalog", "profile-continuation"
PROMPTS, AGENT = "first-request", "agent-continuation"
BUDGETS = {
    PROMPTS: {FIRST: 250},
    AGENT: {HISTORY: 297, TOOL: 1125, CATALOG: 1125, PROFILE: 7000},
}
# Failed sample ordinal in each interrupted attempt. Later slots were never attempted.
INTERRUPTED = {("2026-12-21", 2): 4, ("2026-12-22", 1): 3, ("2026-12-22", 2): 4}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def times(values, count, label):
    require(len(values) == count and all(type(x) in (int, float) and isfinite(x) and x >= 0
                                         for x in values), label)


def first_samples(metric):
    raw = metric["rawMs"]
    require(len(raw) == len(metric["pairs"]) == 5, "five independent prompt workers")
    samples = []
    for row, pair in zip(raw, metric["pairs"], strict=True):
        times(row, 4, "first and three subsequent prompts")
        later = median(row[1:])
        excess = row[0] - later  # Deltas may legitimately be negative.
        require(pair == dict(firstMs=row[0], laterMs=later, excessMs=excess), "prompt delta")
        samples.append(excess)
    return samples


def staged_samples(key, metric):
    if key == CATALOG:
        parts = ("firstMs", "repeatMs")
    elif key == PROFILE:
        parts = ("bootMs", "turnsMs", "closeMs")
    else:
        parts = ("resumeMs", "turnsMs", "flushMs")
    samples = []
    for row in metric["stages"]:
        values = [row[name] for name in parts]
        times(values + [row["totalMs"]], len(parts) + 1, key)
        require(isclose(sum(values), row["totalMs"], rel_tol=0, abs_tol=1e-6), key + " stage sum")
        if key == CATALOG:
            require(row["children"] == 16, "child count")
        else:
            expected = {HISTORY: (40, 0), TOOL: (40, 160), PROFILE: (200, 800)}
            require((row["requests"], row["toolCalls"]) == expected[key], key + " workload")
        samples.append(row["totalMs"])
    if key == PROFILE and len(samples) == 5:
        require(metric["stageMediansMs"] == {p: median(r[p] for r in metric["stages"]) for p in parts},
                "profile medians must be calculated separately")
    return samples


def check_metric(key, metric, budget, interrupted):
    require(metric["budgetMs"] == budget, key + " fixed budget")
    samples = first_samples(metric) if key == FIRST else staged_samples(key, metric)
    require(samples == metric["samplesMs"] and metric["observed"] == len(samples), key + " raw samples")
    if interrupted:
        require(len(samples) == interrupted - 1 and metric["failedSample"] == interrupted
                and metric["unattempted"] == list(range(interrupted + 1, 6)), "missing slot accounting")
        require(metric["status"] == "MISSING" and metric["medianMs"] is None and "stageMediansMs" not in metric,
                "partial groups cannot have a score")
        require(metric["cause"] == "initialize timed out after 15000ms"
                and metric["failure"] == dict(exitCode=1, signal=None, timedOut=False),
                "SDK initialization timeout, outer process exited 1")
        return False
    require(len(samples) == 5 and not {"failedSample", "failure", "unattempted", "cause"}.intersection(metric),
            key + " complete attempt")
    score = median(samples)
    passed = score <= budget
    require(metric["medianMs"] == score and metric["status"] == ("OK" if passed else "OVER"), key + " score")
    if key == TOOL:
        heap = [s["retainedHeapMb"] for s in metric["stages"]]
        times(heap, 5, "retained heap in MiB")
        require(metric["heapBudgetMb"] == 28.75 and metric["heapMedianMb"] == median(heap), "heap median")
        result = "skipped_after_time"
        if passed:
            result = "passed" if median(heap) <= 28.75 else "failed"
        require(metric["heapAssertionReached"] is passed and metric["heapAssertion"] == result,
                "a skipped heap assertion is not a pass")
        return result == "passed"
    return passed


def check_host(data):
    require((data["commit"], data["releaseVersion"], data["node"], data["platform"], data["arch"])
            == (PIN, VERSION, "v24.22.3", "win32", "x64"), "Windows release identity")
    runs = data["runs"]
    keys = [(r["day"], r["suite"], r["attempt"]) for r in runs]
    expected = [(day, suite, attempt) for day in ("2026-12-20", "2026-12-21", "2026-12-22")
                for suite in (PROMPTS, AGENT)
                for attempt in ((1, 2) if suite == AGENT or day == "2026-12-21" else (1,))]
    require(keys == expected, "chronological attempts including whole-file retries")
    turns = []
    for run in runs:
        suite = run["suite"]
        budgets = BUDGETS[suite]
        metrics = run["metrics"]
        require(metrics.keys() == budgets.keys(), "missing or unexpected metric")
        interruption = INTERRUPTED.get((run["day"], run["attempt"])) if suite == AGENT else None
        failed = sum(not check_metric(k, metrics[k], b, interruption if k == PROFILE else None)
                     for k, b in budgets.items())
        tests, seeds = (2, 0) if suite == PROMPTS else (13, 2)
        zero = seeds + sum(m["observed"] for m in metrics.values())
        require((run["seeds"], run["zero"], run["workers"]) == (seeds, zero, zero + int(bool(interruption))),
                "worker accounting including seeds")
        require((run["tests"], run["passed"], run["exit"]) == (tests, tests - failed, int(failed > 0)),
                "whole-file test outcome")
        if suite == AGENT:
            turns.extend(stage["turnsMs"] for stage in metrics[PROFILE]["stages"])
    require(sum(r["workers"] for r in runs) == 148 and sum(r["zero"] for r in runs) == 145, "worker totals")
    require(len(turns) == 23 and min(turns) > 7000, "turns-only comparison")
    return (f"Host: {len(runs)} attempts, 145/148 workers exited 0. 23 completed profiles, "
            f"turns alone {min(turns)/1000:.2f}–{max(turns)/1000:.2f} s. Three incomplete groups.")


def check_open(data):
    require(PIN in data["source"] and data["version"] == VERSION, "session-open source")
    budgets = {"retry-heavy-reopen/first-history/totalMs": 250}
    for group, opening, history, resume in (("first-open", 550, 550, 562), ("post-upgrade-reopen", 63, 120, 100)):
        budgets.update({f"{group}/phases/openMs": opening, f"{group}/phases/sessionRestoreMs": 60,
                        f"{group}/phases/projectionMs": 35, f"{group}/first-history/totalMs": history,
                        f"{group}/agent-resume/totalMs": resume})
    runs = data["runs"]
    require([r["attempt"] for r in runs] == [1, 2], "session-open retry")
    for run, misses in zip(runs, (9, 8), strict=True):
        require(run["times"].keys() == budgets.keys(), "11 session-open endpoints")
        require((run["completedWorkers"], run["oldSpace128MiBCompletions"], run["vitestExitCode"]) == (42, 6, 1),
                "session-open worker and suite result")
        over = []
        for name, budget in budgets.items():
            m = run["times"][name]
            times(m["samplesMs"], 5, name)
            value = median(m["samplesMs"])
            require(m["medianMs"] == value and m["budgetMs"] == budget, name + " median and budget")
            if value > budget:
                over.append(name)
        # The three phase windows share one test and the same five workers.
        cases = {name.rsplit("/", 1)[0] for name in over}
        require(len(over) == run["endpointsAboveBudget"] == misses
                and len(cases) == run["measuredCasesAboveBudget"] == 7, "timing windows versus tests")
    return "Session open: 84 worker completions. Over budget: 9/11 then 8/11 endpoints, 7 timed cases each."


def check_community(data):
    require(data["upstream"] == PIN and (data["baselineRound"], data["repeatedRound"]) == (2, 3),
            "community control runs")
    packs = data["controls"]["packs"]
    repeated = data["secondControl"]["packs"]
    require([p["name"] for p in packs] == ["suite.yml", "suite-long.yml", "suite-hard.yml"], "suite set")
    ids = set()
    for pack, other in zip(packs, repeated, strict=True):
        tasks = pack["tasks"]
        totals = pack["totals"]
        require(all(pack[k] == other[k] for k in ("name", "sha256", "totals")), "separate repeated control")
        require(len(tasks) == totals["tasks"] and sum(len(t["checks"]) for t in tasks) == totals["checks"],
                "task and check denominators")
        ids.update(t["id"] for t in tasks)
        for variant in ("blank", "reference"):
            failures = []
            count = 0
            for task in tasks:
                checks = [c[variant] for c in task["checks"]]
                require(checks and all(type(c) is bool for c in checks)
                        and sum(checks) == task[variant + "Checks"], "individual check results")
                count += sum(checks)
                if not all(checks):
                    failures.append(task["id"])
            require(totals[variant] == dict(passed=len(tasks) - len(failures), checksPassed=count),
                    "whole-task pass requires every check")
            if variant == "reference":
                require(failures == other["failed"], "repeated reference failures")
    require(len(ids) == sum(p["totals"]["tasks"] for p in packs) == 15
            and sum(p["totals"]["checks"] for p in packs) == 62, "community totals")
    for variant, tasks, checks in (("blank", 0, 33), ("reference", 14, 61)):
        require(sum(p["totals"][variant]["passed"] for p in packs) == tasks
                and sum(p["totals"][variant]["checksPassed"] for p in packs) == checks, variant)
    require(repeated[-1]["failed"] == ["plugin-mcp-bridge"], "full suite failure")
    require(data["focused"] == [dict(run=i, checksPassed=n, ok=n == 5) for i, n in enumerate((4, 5, 5), 1)],
            "standalone reruns must remain separate")
    return "Community controls: 0/15 tasks (33/62 checks) blank, 14/15 (61/62) reference. Focused reruns: 2/3."


def reject_changes(check, data, changes):
    """Test semantics in memory, independently of the capture fingerprints."""
    for path, replacement in changes:
        changed = deepcopy(data)
        row = changed
        for key in path[:-1]:
            row = row[key]
        row[path[-1]] = replacement
        try:
            check(changed)
        except ValueError:
            continue
        raise ValueError(f"invalid edit accepted at {path}")
    return len(changes)


def main():
    partial = ("runs", 8, "metrics", PROFILE)
    checks = [
        (BASE / "data/host.json", "b1f81cbf5c0c6a3d180c5bbd022693ede0c6423dfc9ae039de7c50fcd6b9431e",
         check_host, [
             (partial + ("medianMs",), 15000),
             (partial + ("unattempted",), [5]),
             (partial + ("failure", "timedOut"), True),
             (partial + ("stages", 1, "toolCalls"), 799),
             (partial + ("stages", 0, "bootMs"), 0),
             (("runs", 7, "metrics", FIRST, "rawMs", 0, 0), 0),
             (("runs", 8, "metrics", TOOL, "heapAssertion"), "passed"),
             (("runs", 8, "metrics", TOOL, "budgetMs"), 1126),
             (("runs", 9, "attempt"), 1),
         ]),
        (RESEARCH / "session-open.json", "22dea40c27583fa01557397616e8994e615e51d7d3bb918dc8d91635ac9fa09b",
         check_open, [
             (("runs", 1, "measuredCasesAboveBudget"), 8),
             (("runs", 0, "times", "first-open/phases/openMs", "samplesMs"), [2890.1]),
         ]),
        (RESEARCH / "community-bmk.json", "c742ca94340bafc73737d67aa09de357deced9176f11724025ef900f6aaaf57c",
         check_community, [
             (("controls", "packs", 2, "tasks", -1, "checks", 0, "reference"), True),
             (("secondControl", "packs", 2, "totals", "reference", "passed"), 5),
             (("focused", 0, "ok"), True),
         ]),
    ]
    rejected = 0
    for path, digest, check, changes in checks:
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        data = json.loads(raw)
        report = check(data)
        require(sha256(raw).hexdigest() == digest, "capture bytes changed in " + path.name)
        rejected += reject_changes(check, data, changes)
        print(report)
    print(f"Rejected {rejected} inconsistent edits. No new benchmark was run.")


if __name__ == "__main__":
    main()
