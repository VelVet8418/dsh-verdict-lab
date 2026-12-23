"""Recompute the paired comparison and audit every published sample. No network or Node required."""
from datetime import datetime
from decimal import Decimal
import json
from math import isfinite
from pathlib import Path
import runpy
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
replay = runpy.run_path(str(HERE / "run.py"))
require, pinned = replay["require"], replay["pinned"]
reject = runpy.run_path(str(HERE.parent / "check_host.py"))["reject_changes"]
CAPTURE = "1fcc668205bb7fde392544a3f9a86f64fcf20a43c3e6fb101a1c1aa27643d409"
INPUT = "1fc1b2fd4a7b2c2ea9ed611d08cfeef58748d1ad1de15eb41a7b2043c327d100"
RECORDS = "b419d985dd51f4ccd387235f1ac4c5f787e2994ef3d02284a760d36f72f1dfb4"


def validate(report, experiment):
    require((report["commit"], report["version"], report["node"], report["platform"], report["arch"],
             report["availableParallelism"]) == ("9e7a0955611d0ce6ad198b8b750cbb90ee1d120b", "0.3.0-rc.4",
                                                "v24.22.3", "linux", "x64", 2), "platform")
    require(report["planSha256"] == experiment["PLAN"] and report["workload"] == experiment["WORK"]
            and report["budgetMs"] == 250, "plan, workload, budget")
    rows = report["runs"]
    require([(r["pair"], r["side"]) for r in rows] == [
        (index, letter) for index, order in enumerate(experiment["ORDER"]) for letter in order], "pair order")
    finish = None
    paired = {}
    for row in rows:
        side = row["side"]
        require(row["pilot"] is (row["pair"] == 0), "excluded pilot")
        require(row["medianMs"] is not None, "incomplete attempt prevents verification of this complete design")
        start = datetime.strptime(row["started"], "%Y-%m-%dT%H:%M:%S.%fZ")
        require(finish is None or start >= finish, "overlap")
        finish = datetime.strptime(row["finished"], "%Y-%m-%dT%H:%M:%S.%fZ")
        require(start < finish, "timestamps")
        require((row["inputSha256"], row["recordsSha256"], row["entrySha256"]) ==
                (INPUT, RECORDS, experiment["HASHES"][side]), "input, output records or loaded module")
        require(row["workerExits"] == [0]*5 and row["hookHits"] == [1]*5, "worker receipts")
        raw, samples = row["rawMs"], row["samplesMs"]
        require(len(raw) == len(samples) == 5 and all(type(n) in (int, float) and isfinite(n) and n > 0
                                                     for n in raw + samples), "five complete measurements")
        require([round(n, 1) for n in raw] == samples and median(samples) == row["medianMs"]
                and row["exit"] == int(row["medianMs"] > 250), "score or assertion")
        if not row["pilot"]:
            paired.setdefault(row["pair"], {})[side] = Decimal(str(row["medianMs"]))
    return paired


def check(report):
    paired = validate(report, replay)
    deltas = [p["B"] - p["A"] for p in paired.values()]
    wins = sum(x < 0 for x in deltas)
    over = [sum(p[k] > 250 for p in paired.values()) for k in ("A", "B")]
    return (f"Six pairs, 60 measured workers plus 10 excluded pilot workers. B - A (ms): "
            f"{', '.join(map(str, deltas))}. Median {median(deltas):.2f} ms. B lower {wins}/6. "
            f"Over 250 ms: A {over[0]}/6, B {over[1]}/6.")


def main(args):
    pinned(HERE / "plan.md", replay["PLAN"])
    pinned(HERE.parent / "retry-index/runtime.patch", "4a1ade0e924091189baa09212d482b44918d5e65dab05b05784c5fea088ccfac")
    if args:
        print(check(json.loads(Path(args[0]).read_bytes())))
        return
    capture = json.loads(pinned(HERE / "results.json", CAPTURE))
    print(check(capture))
    edits = [(("runs", pos, name, *tail), value) for pos, name, tail, value in [
        (0, "pilot", (), False), (1, "hookHits", (2,), 0), (2, "rawMs", (0,), 1), (3, "recordsSha256", (), "x"),
        (4, "side", (), "A"), (5, "workerExits", (1,), 1), (6, "inputSha256", (), "x"),
        (7, "entrySha256", (), "x"), (8, "medianMs", (), 250), (9, "started", (), capture["runs"][0]["started"]),
        (10, "samplesMs", (), [100]), (11, "pair", (), 0), (12, "medianMs", (), None),
        (13, "exit", (), 1-capture["runs"][13]["exit"])]]
    print(f"Verified offline, rejected {reject(check, capture, edits)} inconsistent edits.")


if __name__ == "__main__":
    main(sys.argv[1:])
