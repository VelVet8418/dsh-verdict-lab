"""Offline audit for the two Linux launch profiles, including order effects and missing pairs."""
from datetime import datetime
import json
from math import isclose, isfinite
from pathlib import Path
import runpy
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
runner = runpy.run_path(str(HERE / "run.py"))
pinned, require = runner["pinned"], runner["require"]
reject = runpy.run_path(str(HERE.parent / "check_host.py"))["reject_changes"]
CAPTURE = "b03e4412f7d304ad476e9e902c01fe9728cd06538b3d024a86f4cd905ab24f44"
PROFILES = ["sdk", "sdk-minimal"]


def positive(n):
    return type(n) in (int, float) and isfinite(n) and n > 0


def validate(row):
    sdk = row["profile"] == "sdk"
    require((row["initLimitMs"], row["workerLimitMs"]) == ((30000, 90000) if sdk else (15000, 60000)),
            "deadlines")
    require(row["resolverSha256"] == runner["VERSIONS"][row["side"]], "selected resolver")
    status = row["status"]
    if status != "complete":
        require(not row["pilot"] and row["bootMs"] is None, "ineligible attempt")
        require(status in {"failed", "worker_timeout", "spawn_failed", "invalid", "init_timeout", "request_timeout"},
                "failure category")
        require((row["exit"] == 0) == (status == "invalid"), "exit category")
        return
    require(row["exit"] == 0 and row["signal"] is None and row["hits"] == 1 and row["storageLoaded"] is True,
            "worker exit and loaded modules")
    require(positive(row["bootMs"]), "boot duration")
    if sdk:
        require(len(row["promptToRequestMs"]) == 4 and all(positive(t) for t in row["promptToRequestMs"]),
                "four new conversations")
    else:
        require((row["requests"], row["toolCalls"]) == (200, 800), "minimal workload")
        phases = [row[name] for name in ("bootMs", "turnsMs", "closeMs")]
        require(all(positive(t) for t in phases) and isclose(sum(phases), row["totalMs"], abs_tol=1e-6, rel_tol=0),
                "stage sum")


def compare(rows, profile):
    selected = {(r["pair"], r["side"]): r["bootMs"] for r in rows if r["profile"] == profile and not r["pilot"]}
    differences = {}
    for pair in range(1, 9):
        a, b = selected[pair, "A"], selected[pair, "B"]
        if a is not None and b is not None:
            differences[pair] = a - b
    count = len(differences)
    if count < 6:
        return f"{profile}: {count}/8 pairs. Insufficient paired data."
    ab = median(d for pair, d in differences.items() if pair % 2)
    ba = median(d for pair, d in differences.items() if not pair % 2)
    faster = sum(d > 0 for d in differences.values())
    deltas = ", ".join(f"{i}={d:+.3f}" for i, d in differences.items())
    return (f"{profile}: {count}/8 pairs, B faster {faster}/{count}, median A - B {median(differences.values()):+.3f} ms, "
            f"AB {ab:+.3f} ms, BA {ba:+.3f} ms. Differences in ms: {deltas}.")


def check(data):
    require((data["node"], data["platform"], data["arch"], data["availableParallelism"]) ==
            ("v24.22.3", "linux", "x64", 2), "runtime")
    require(data["commit"] == "9e7a0955611d0ce6ad198b8b750cbb90ee1d120b" and data["releaseVersion"] == "0.3.0-rc.4",
            "source")
    require((data["planSha256"], data["versions"], data["storage"]) ==
            (runner["PLAN"], runner["VERSIONS"], runner["STORAGE"]), "versions and plan")
    rows = data["runs"]
    expected = []
    for i in range(9):
        forward = i == 0 or i % 2
        for profile in PROFILES if forward else reversed(PROFILES):
            for side in "AB" if forward else "BA":
                expected.append((i, profile, side, i == 0))
    require([(r["pair"], r["profile"], r["side"], r["pilot"]) for r in rows] == expected, "order including pilot")
    require(len({r["homeChars"] for r in rows}) == 1, "equal home lengths")
    finish = None
    for r in rows:
        validate(r)
        start = datetime.strptime(r["started"], "%Y-%m-%dT%H:%M:%S.%fZ")
        require(finish is None or start >= finish, "overlap")
        finish = datetime.strptime(r["finished"], "%Y-%m-%dT%H:%M:%S.%fZ")
        require(start < finish, "elapsed time")
    return [compare(rows, p) for p in PROFILES]


if __name__ == "__main__":
    pinned(HERE / "plan.md", runner["PLAN"])
    if len(sys.argv) == 2:
        print(*check(json.loads(Path(sys.argv[1]).read_bytes())), sep="\n")
    else:
        capture = json.loads(pinned(HERE / "results.json", CAPTURE))
        print(*check(capture), sep="\n")
        edits = [(("runs", n, k), value) for n, k, value in [
            (0, "pilot", False), (1, "hits", 0), (2, "toolCalls", 799), (3, "totalMs", 0),
            (4, "side", "B"), (5, "status", "init_timeout"), (6, "bootMs", 15000),
            (7, "storageLoaded", False), (8, "resolverSha256", "x"), (9, "homeChars", 0),
            (10, "promptToRequestMs", [1]), (11, "exit", 1), (12, "initLimitMs", 10000),
            (13, "started", capture["runs"][0]["started"])]]
        print(f"Verified offline. Rejected {reject(check, capture, edits)} inconsistent edits.")
