"""Reduce this Linux run shape to two public files. Stop on unexpected workloads or outcomes."""
import json
from pathlib import Path
import re
from statistics import median
import sys


def require(value, label):
    if not value:
        raise ValueError(label)


def select(row, fields):
    return {key: row[key] for key in fields.split()}


def host(run, workers, payloads):
    first = run["suite"] == "first-request"
    tests, seeds = (2, 0) if first else (13, 2)
    seed = [w for w in workers if w.get("mode") == "seed"]
    require(len(seed) == seeds and all(w["report"] == {"seeded": True} for w in seed), "seed")
    metrics = {}
    for score, data in zip(run["results"], payloads, strict=True):
        suite, key = score["benchmark"].split("/")
        require(score["benchmark"] == data["benchmark"] and suite == run["suite"], key)
        rows = [w["report"] for w in workers if first or w["mode"] == key]
        if first:
            raw = [r["promptToRequestMs"] for r in rows]
            samples = [dict(firstMs=t[0], laterMs=median(t[1:]), excessMs=t[0]-median(t[1:])) for t in raw]
            attributes = dict(rawMs=raw, pairs=samples)
        else:
            samples = rows
            fields = {"catalog": "firstMs repeatMs totalMs children",
                      "profile-continuation": "bootMs turnsMs closeMs totalMs requests toolCalls"}
            use = fields.get(key, "resumeMs turnsMs flushMs totalMs requests toolCalls retainedHeapMb")
            attributes = dict(stages=[select(row, use) for row in samples])
        values = [r["excessMs" if first else "totalMs"] for r in samples]
        require(len(values) == 5 and samples == data["samples"] and median(values) == score["ms"]
                and score["budgetMs"] == data["budgetMs"] and median(values) <= score["budgetMs"], key)
        if key == "profile-continuation":
            attributes["stageMediansMs"] = {k: median(s[k] for s in samples) for k in ("bootMs", "turnsMs", "closeMs")}
        if key == "tool-continuation":
            heap = median(r["retainedHeapMb"] for r in samples)
            require(heap <= data["retainedHeapBudgetMb"], key)
            attributes.update(heapMedianMb=heap, heapBudgetMb=data["retainedHeapBudgetMb"],
                              heapAssertionReached=True, heapAssertion="passed")
        metrics[key] = dict(budgetMs=score["budgetMs"], samplesMs=values, medianMs=score["ms"],
                            status="OK", observed=len(values), **attributes)
    require(len(metrics) * 5 + seeds == len(workers) and run["exitCode"] == 0, "host exit")
    return dict(suite=run["suite"], attempt=run["attempt"], workers=len(workers), seeds=seeds, passed=tests,
                tests=tests, exit=run["exitCode"], day=run["started"][:10], zero=len(workers), metrics=metrics)


def session(run, workers, payloads):
    require(len(workers) == 42 and len(payloads) == 13 and len(run["results"]) == 11, "session size")
    require(workers[0]["mode"] == "agent-resume" and workers[0]["report"]["events"] == 1202, "fixture")
    pos = 1
    times, heap = {}, {}
    for data in payloads:
        tag = data["benchmark"]
        key = tag.removeprefix("session-open/")
        if key.endswith("-constrained"):
            require(workers[pos]["heapLimitMb"] == data["heapLimitMb"] == 128
                    and data["report"] == workers[pos]["report"], key)
            pos += 1
            continue
        if key.startswith("retry-heavy"):
            require(data["events"] == 30123 and data["retryEvents"] == 20000, key)
        else:
            require(data["logicalInputEvents"] == 127400, key)
        group = workers[pos:pos+5]
        pos += 5
        require(all("heapLimitMb" not in w for w in group), key)
        for score in run["results"]:
            if score["benchmark"] != tag:
                continue
            name = score["metric"]
            metric = data["result"][name]
            raw = [w["report"].get("phases", w["report"])[name] for w in group]
            budget = data["budgetMs"] if name == "totalMs" else data["budgetsMs"][name[:-2]]
            require(all(abs(a-b) <= .050001 for a, b in zip(raw, metric["samples"], strict=True))
                    and median(metric["samples"]) == metric["median"] == score["ms"]
                    and budget == score["budgetMs"], key)
            times[key + "/" + name] = dict(medianMs=score["ms"], budgetMs=budget,
                                            samplesMs=metric["samples"], rawMs=raw)
        if key.endswith("/agent-resume"):
            values = [w["report"]["retained"]["heapUsedMb"] for w in group]
            require(values == data["result"]["retainedHeapMb"]["samples"], key)
            heap[key.split("/")[0]] = dict(medianMiB=median(values), budgetMiB=data["retainedHeapBudgetMb"],
                                           samplesMiB=values)
    misses = [k for k, m in times.items() if m["medianMs"] > m["budgetMs"]]
    require(pos == len(workers) and len(times) == 11 and run["exitCode"] == 1
            and misses == ["retry-heavy-reopen/first-history/totalMs"], "session outcome")
    return dict(**select(run, "attempt started finished"), vitestExitCode=run["exitCode"], tests=19, passed=18,
                completedWorkers=len(workers), oldSpace128MiBCompletions=sum(w.get("heapLimitMb") == 128 for w in workers),
                endpointsAboveBudget=len(misses), measuredCasesAboveBudget=len({k.rsplit("/", 1)[0] for k in misses}),
                agentRetainedHeap=heap, times=times)


def main(directory, log, out):
    record = json.loads((directory / "results.json").read_bytes())
    runtime = select(record["runtime"], "platform arch node availableParallelism")
    hosts = dict(**select(record, "commit releaseVersion"), **runtime, runs=[])
    sessions = dict(source="https://github.com/deepseek-ai/deepseek-harness/tree/" + record["commit"]
                    + "/benchmarks/session-open", version=record["releaseVersion"], tools=record["toolVersions"],
                    runtime=runtime, workload=dict(turns=200, releasedV0Events=127400, upgradedGeneration="current-v4",
                                                   retryHeavyEvents=30123, retryEvents=20000), runs=[])
    failures = re.findall(r"\bTests\s+(\d+) failed\s*\|\s*(\d+) passed\s*\((\d+)\)", log.read_text(encoding="utf8"))
    require(failures == [("1", "18", "19")] * 2, "Vitest failure summaries")
    for run in record["runs"]:
        file = directory / f"{run['suite']}-{run['attempt']}.json"
        data = json.loads(file.read_bytes())
        workers = data["workers"]
        require(len(workers) == run["workers"] and run["signal"] is None and all(
            w["exitCode"] == 0 and not w["timedOut"] and w["signal"] is None for w in workers), "worker exits")
        is_session = run["suite"] == "session-open"
        target, build = (sessions, session) if is_session else (hosts, host)
        target["runs"].append(build(run, workers, data["payloads"]))
    require(len(hosts["runs"]) == len(sessions["runs"]) == 2, "attempts")
    out.mkdir()
    for name, data in [("host", hosts), ("session-open", sessions)]:
        (out / (name + ".json")).write_bytes((json.dumps(data, indent=2, allow_nan=False) + "\n").encode())


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("extract.py RUN_DIRECTORY STDERR_LOG NEW_DIRECTORY")
    main(*(Path(arg) for arg in sys.argv[1:]))
