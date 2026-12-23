"""Audit the published Linux capture offline. Python 3.10+ and standard library only."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from statistics import median

HERE = Path(__file__).resolve().parent
shared = runpy.run_path(str(HERE.parent / "check_host.py"))
require, times, reject = (shared[k] for k in ("require", "times", "reject_changes"))
RUNTIME = dict(platform="linux", arch="x64", node="v24.22.3", availableParallelism=2)
RETRY = "retry-heavy-reopen/first-history/totalMs"


def verify_host(data):
    require(data["commit"] == shared["PIN"] and data["releaseVersion"] == shared["VERSION"]
            and all(data[k] == v for k, v in RUNTIME.items()), "Linux identity")
    first, agent = data["runs"]
    for run, suite, tests, seeds in [(first, "first-request", 2, 0), (agent, "agent-continuation", 13, 2)]:
        require((run["day"], run["suite"], run["attempt"]) == ("2026-12-22", suite, 1), "attempt")
        budgets = shared["BUDGETS"][suite]
        require(run["metrics"].keys() == budgets.keys(), "metric list")
        for key, budget in budgets.items():
            require(shared["check_metric"](key, run["metrics"][key], budget, None), key)
        workers = 5 * len(budgets) + seeds
        require((run["workers"], run["zero"], run["seeds"]) == (workers, workers, seeds), "worker counts")
        require((run["tests"], run["passed"], run["exit"]) == (tests, tests, 0), "host outcomes")


def verify_session(data):
    require(data["runtime"] == RUNTIME and shared["PIN"] in data["source"] and data["version"] == shared["VERSION"],
            "session identity")
    require(data["workload"] == dict(turns=200, releasedV0Events=127400, upgradedGeneration="current-v4",
                                     retryHeavyEvents=30123, retryEvents=20000), "synthetic workload")
    budgets = {RETRY: 250}
    for name, opening, history, resume in [("first-open", 550, 550, 562), ("post-upgrade-reopen", 63, 120, 100)]:
        budgets.update({f"{name}/phases/openMs": opening, f"{name}/phases/sessionRestoreMs": 60,
                        f"{name}/phases/projectionMs": 35, f"{name}/first-history/totalMs": history,
                        f"{name}/agent-resume/totalMs": resume})
    require([r["attempt"] for r in data["runs"]] == [1, 2], "retry order")
    for run in data["runs"]:
        require(run["times"].keys() == budgets.keys(), "session endpoints")
        require((run["completedWorkers"], run["oldSpace128MiBCompletions"]) == (1 + 35 + 6, 6), "worker counts")
        failed = []
        for name, budget in budgets.items():
            item = run["times"][name]
            raw, samples = item["rawMs"], item["samplesMs"]
            times(raw, 5, name)
            times(samples, 5, name)
            require([round(v, 1) for v in raw] == samples and median(samples) == item["medianMs"]
                    and item["budgetMs"] == budget, name)
            if median(samples) > budget:
                failed.append(name)
        require(failed == [RETRY] and min(run["times"][RETRY]["rawMs"]) > 250, "retry-heavy timings")
        groups = {k.rsplit("/", 1)[0] for k in failed}
        require(run["endpointsAboveBudget"] == len(failed) and run["measuredCasesAboveBudget"] == len(groups),
                "phase windows versus cases")
        require((run["vitestExitCode"], run["tests"], run["passed"]) == (1, 19, 19 - len(groups)), "suite outcome")
        require(run["agentRetainedHeap"].keys() == {"first-open", "post-upgrade-reopen"}, "resume scenarios")
        for metric in run["agentRetainedHeap"].values():
            times(metric["samplesMiB"], 5, "retained heap")
            require(median(metric["samplesMiB"]) == metric["medianMiB"] <= metric["budgetMiB"] == 33, "heap")


def main():
    expected = {
        "host.json": "af8703ffa77a9226b12ed0f8f5f2ae11d5130ae6433e8e6e99446997f70c67be",
        "session-open.json": "635ce507518336c4142d57c6e44e2bbfd169377b4b8fafd84a75339530f75d4d",
        "linux.patch": "5ee19f526b9284e679968dcef18adf6dfb92ec3159407c145a29871b631d83da",
        "../../research/run-host.mjs": "e911113ed28436242536dc46696e766598171d4ca5ab027603431a6ca99820d9",
    }
    for name, digest in expected.items():
        require(sha256((HERE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest, name)
    host = json.loads((HERE / "host.json").read_bytes())
    session = json.loads((HERE / "session-open.json").read_bytes())
    verify_host(host)
    verify_session(session)
    changes = reject(verify_host, host, [
        (("runs", 0, "metrics", "first-conversation", "rawMs", 0, 0), 0),
        (("runs", 1, "metrics", "profile-continuation", "stages", 0, "toolCalls"), 799),
        (("runs", 1, "metrics", "tool-continuation", "heapAssertionReached"), False),
        (("runs", 1, "zero"), 21)])
    changes += reject(verify_session, session, [
        (("runs", 0, "times", RETRY, "rawMs", 0), 250),
        (("runs", 0, "times", RETRY, "budgetMs"), 400),
        (("runs", 1, "oldSpace128MiBCompletions"), 5),
        (("runs", 1, "vitestExitCode"), 0),
        (("runs", 1, "measuredCasesAboveBudget"), 2),
        (("runs", 1, "agentRetainedHeap", "first-open", "medianMiB"), 0)])
    print(f"Linux capture verified offline. 111 worker completions, retry-heavy history over budget twice. "
          f"Rejected {changes} inconsistent edits.")


if __name__ == "__main__":
    main()
