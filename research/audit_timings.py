"""Recompute the elapsed-time decisions from public samples, not from exit codes."""
from math import isclose, isfinite
from pathlib import Path
from statistics import median
import json


def require(condition, name):
    if not condition:
        raise ValueError(name)


def check(folder):
    def read(filename):
        return json.loads((folder / filename).read_text(encoding="utf-8"))

    data = read("host-timings.json")
    early = read("first-request.json")
    require(early["commit"] == data["commit"] == "9e7a0955611d0ce6ad198b8b750cbb90ee1d120b", "pin")
    require(early["runs"][0]["results"] == [] and data["earlier"]["diagnostic"]["verdict"] is None,
            "early launch must stay unscored")
    require(len(data["earlier"]["preflight"]["failures"]) == 2, "missing preflight")
    first = {"first-conversation": 250}
    scenarios = {"request-history": 297, "tool-continuation": 1125, "catalog": 1125, "profile-continuation": 7000}
    runs = data["runs"]
    require([(r["suite"], r["attempt"]) for r in runs] ==
            [("first-request", 1), ("agent-continuation", 1), ("agent-continuation", 2)], "suite order")
    for run, limits, seeds, failed, passed in zip(runs, [first, scenarios, scenarios], [0, 2, 2],
                                                  [0, 1, 3], [2, 12, 10], strict=True):
        name = run["suite"]
        require(run["seedWorkers"] == seeds and run["workers"] == run["workersExitedZero"] ==
                seeds + 5 * len(limits), name)
        require(run["signal"] is None and run["exitCode"] == int(failed > 0), "vitest status")
        require(run["vitest"] == {"failed": failed, "passed": passed}, "test counts")
        require([r["benchmark"] for r in run["results"]] == [name + "/" + key for key in limits], "scenarios")
        misses = []
        for row, (key, budget) in zip(run["results"], limits.items(), strict=True):
            require(row["budgetMs"] == budget, key)
            if key == "first-conversation":
                prompts = row["promptToRequestMs"]
                require(all(len(x) == 4 and all(isfinite(t) and t >= 0 for t in x) for x in prompts), key)
                values = [x[0] - median(x[1:]) for x in prompts]
            else:
                values = [s["totalMs"] for s in row["samples"]]
                require(all(isfinite(v) and v >= 0 for v in values), key)
                if key == "profile-continuation":
                    for s in row["samples"]:
                        require(s["requests"] == 200 and s["toolCalls"] == 800, "incomplete profile run")
                        require(all(s[k] >= 0 for k in ("bootMs", "turnsMs", "closeMs")), "negative duration")
                        require(isclose(s["totalMs"], s["bootMs"] + s["turnsMs"] + s["closeMs"],
                                        abs_tol=1e-6), "incomplete timing")
            require(len(values) == 5 and median(values) == row["ms"], "median " + key)
            if median(values) > budget:
                misses.append(key)
        require(len(misses) == failed, "disagreement with recorded failures")
        print(name, run["attempt"], "over budget:", ", ".join(misses) or "none")
    print("49 worker exits, 45 measured samples. Timing records consistent, not all budgets met.")


if __name__ == "__main__":
    check(Path(__file__).resolve().parent)
