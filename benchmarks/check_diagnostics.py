"""Recompute observed Windows diagnostics. Each experiment has its own denominator."""
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import median

SOURCE = Path(__file__).resolve().parent / "data/diagnostics.json"
DIGEST = "d7445b195e28f2c9f53c46d2be77ea74628e8e771901ac13af981e6de9f805a2"
PIN = "9e7a0955611d0ce6ad198b8b750cbb90ee1d120b"
A, B = "original", "candidate"
FIRST, LONG = "first-request", "agent-continuation"
COLUMNS = "turnMs toolWindowMs resolveMs statMs readMs emitMs formatMs gapMs".split()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def positive(x):
    return type(x) in (int, float) and isfinite(x) and x > 0


def close(x, y):
    return isclose(x, y, rel_tol=0, abs_tol=1e-6)


def sequence(rows, order):
    require(len(rows) == 6, "six planned pairs")
    for i, row in enumerate(rows, 1):
        require(row["pair"] == i and row["order"] == (order if i % 2 else order[::-1]), "pair order")


def five(rows):
    require([r["index"] for r in rows] == [1, 2, 3, 4, 5], "five sequential workers")


def long_run(row):
    require((row["requests"], row["toolCalls"]) == (200, 800), "profile workload")
    phases = [row[key] for key in ("bootMs", "turnsMs", "closeMs")]
    require(all(map(positive, phases)) and close(sum(phases), row["totalMs"]), "profile phase sum")


def worker(row, prompt=False):
    ok = row["valid"]
    require(type(ok) is bool and row["initializeTimeout"] is (not ok)
            and row["exitCode"] == int(not ok), "worker outcome")
    if not ok:
        require(row["bootMs"] is None and set(row) <= {"index", "valid", "initializeTimeout", "exitCode", "bootMs"},
                "timeout must not carry a score")
    elif prompt:
        raw = row["rawMs"]
        require(positive(row["bootMs"]) and len(raw) == 4 and all(map(positive, raw)), "four prompts")
        later = median(raw[1:])
        require((row["firstMs"], row["laterMs"], row["excessMs"]) == (raw[0], later, raw[0] - later),
                "prompt excess")
    else:
        long_run(row)
    return ok


def resolver(data):
    entries = data["entries"]
    require(entries == 646 and data["calls"] == {A: 2 * entries + 2, "published": 2 * entries + 2, B: entries + 2},
            "canonicalPath counts")
    observed = []
    for key, expected in (("inside", (3082.46, 53.25)), ("micro", (794.34, 48.40))):
        rows = data[key]
        sequence(rows, [A, B])
        differences, percentages = [], []
        for r in rows:
            if key == "inside":
                # Function markers can finish even when the SDK handshake times out.
                for name in (A, B):
                    value = r[name]
                    timeout = name == A and r["pair"] <= 3
                    require(value["initializeTimeout"] is timeout and value["exit"] == int(timeout),
                            "resolver SDK outcome")
                    require(value["bootMs"] is None if timeout else positive(value["bootMs"]), "resolver startup")
                    require(positive(value["observedMs"]) and value["observedMs"] <= value["registrationMs"],
                            "function within registration")
                before, after = r[A]["observedMs"], r[B]["observedMs"]
            else:
                before, after = r["originalMs"], r["candidateMs"]
            require(positive(before) and positive(after) and before > after, key + " paired observations")
            differences.append(before - after)
            percentages.append(100 * (before - after) / before)
        # A median of paired percentages differs from a percentage of two medians.
        require((round(median(differences), 2), round(median(percentages), 2)) == expected, key + " paired median")
        observed.append(f"{key} {median(percentages):.2f}%")
    fifth = data["inside"][4]
    require(fifth[B]["bootMs"] > fifth[A]["bootMs"], "faster function with slower startup")
    return "Resolver time reductions across six pairs each: " + ", ".join(observed) + "."


def pairs(rows, order, expected, complete, prompt=False):
    sequence(rows, order)
    hits = {k: [] for k in order}
    paired = 0
    for r in rows:
        for side in order:
            if worker(r[side], prompt):
                hits[side].append(r["pair"])
        both = all(r[side]["valid"] for side in order)
        require(r["complete"] is both, "complete pair")
        paired += int(both)
    require(hits == expected and paired == complete and paired < 4, "pairing threshold and worker counts")
    return paired


def launches(data):
    launch = data["launch"]
    require(set(launch) == {FIRST, LONG}, "launch suites")
    normal = pairs(launch[FIRST], [A, B], {A: [1, 2, 3], B: [1, 2, 3, 4, 6]}, 3, prompt=True)
    minimal = pairs(launch[LONG], [B, A], {A: [], B: [1, 2, 3, 4]}, 0)
    storage = pairs(data["compression"], ["zstd", "none"], {"zstd": [], "none": [1, 5]}, 0)
    percentages = []
    for row in data["compression"]:
        sample = row["none"]
        if sample["valid"]:
            windows = sample["windowsMs"]
            require(len(windows) == 100 and all(map(positive, windows))
                    and close(sum(windows), sample["toolWindowMs"]), "100 tool notification windows")
            pct = 100 * sum(windows) / sample["turnsMs"]
            require(close(pct, sample["toolWindowPct"]), "notification share")
            percentages.append(round(pct, 2))
    require(sorted(percentages) == [66.31, 67.47], "storage diagnostic")
    return (f"Complete pairs: sdk {normal}/6, sdk-minimal {minimal}/6, storage {storage}/6. "
            "All below four pairs. No aggregate launch or storage effect estimated.")


def phases(data):
    first, runs = data["phaseFirst"], data["phase"]
    five(first)
    five(runs)
    require([worker(row, True) for row in first] == [False, True, True, True, True], "phase prompt outcomes")
    for row in runs:
        require(worker(row), "phase success")
        values = row["turnMs"]
        require(len(values) == 100 and all(positive(t) and t > 70 for t in values)
                and close(sum(values), row["turnsMs"]), "phase turn durations")
    fastest = min(sum(sorted(r["turnMs"])[:90]) for r in runs)
    totals = [round(median(r[key] for r in runs), 2) for key in ("totalMs", "bootMs", "turnsMs", "closeMs")]
    require(totals == [23042.31, 6422.35, 17276.05, 84.19] and round(fastest/1000, 2) == 13.63, "phase summary")
    return f"Phase diagnostic: 5/5 profiles. Median total {totals[0]:.2f} ms. Minimum sum for the 90 fastest turns: {fastest/1000:.2f} s."


def traces(data):
    """SDK columns 0:2 and CLI columns 2:8 use independent clocks. Never subtract them."""
    rows = data["trace"]
    five(rows)
    require(data["traceColumns"] == COLUMNS, "trace schema")
    totals, shares = [], []
    for row in rows:
        long_run(row)
        turns = row["turns"]
        require(len(turns) == 100, "trace length")
        for t in turns:
            require(len(t) == 8 and all(type(x) in (int, float) and isfinite(x) and x >= 0 for x in t),
                    "trace timings")
            require(0 < t[1] <= t[0], "SDK tool notifications within a turn")
        cols = list(map(sum, zip(*turns, strict=True)))
        require(close(cols[0], row["turnsMs"]), "turn total")
        # Each CLI column sums eight stage intervals or seven internal gaps.
        totals.append([cols[0], cols[1], sum(cols[2:7]), cols[7], *cols[2:7]])
        shares.append(100 * cols[7] / cols[0])
    medians = [round(median(col), 2) for col in zip(*totals, strict=True)]
    require(medians == [16039.76, 10499.54, 3268.49, 6357.09, 945.91, 678.86, 1563.11, 42.12, 37.05],
            "independent per-process medians")
    require(round(median(shares), 2) == 39.88, "gap fraction")
    return (f"Trace: 500 turns, 4000 file views. Median editor sum {medians[2]:.2f} ms, "
            f"gaps {medians[3]:.2f} ms ({median(shares):.2f}% median share).")


def check(data):
    require((data["commit"], data["releaseVersion"], data["node"]) == (PIN, "0.3.0-rc.4", "v24.22.3"), "release")
    return [resolver(data), launches(data), phases(data), traces(data)]


def main():
    raw = SOURCE.read_bytes().replace(b"\r\n", b"\n")
    data = json.loads(raw)
    reports = check(data)
    require(sha256(raw).hexdigest() == DIGEST, "archived values changed")
    edits = [
        (("calls", B), 647),
        (("inside", 0, A, "bootMs"), 15000),
        (("micro", 0, "candidateMs"), 9999),
        (("launch", FIRST, 3, "complete"), True),
        (("launch", LONG, 0, B, "toolCalls"), 799),
        (("compression", 0, "none", "toolWindowPct"), 100),
        (("phase", 0, "turnMs", 9), 0),
        (("phaseFirst", 0, "bootMs"), 30000),
        (("trace", 0, "turns", 0, 1), 5000),
        (("trace", 0, "turns", 1, 7), -1),
        (("traceColumns", 2), "other"),
    ]
    for path, value in edits:
        copy = deepcopy(data)
        target = copy
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        try:
            check(copy)
        except ValueError:
            continue
        raise ValueError(f"invalid edit accepted at {path}")
    print(*reports, f"Rejected {len(edits)} inconsistent edits. No fresh timing.", sep="\n")


if __name__ == "__main__":
    main()
