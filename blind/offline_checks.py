"""Replay only the first published Pi exercises. No CLI, model or network.

Five log predicates from bit0620/dsh-benchmark, suite.yml L125–157,
8dcda44fa2056d8dfa838251b8716a896ace2f55. Copyright (c) 2026 Bit0620.
See LICENSE-Bit0620.txt (MIT). The sixth predicate follows check-log.mjs.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent
EXERCISE = runpy.run_path(str(ROOT / "exercise.py"))
# Load the original prompt builder only. The CLI is guarded by __main__.
task_for = runpy.run_path(str(ROOT / "run_pi.py"))["task_for"]
score = EXERCISE["SCORE"]
load, need, same = score["load"], score["need"], score["same"]
LOG_SHA = "48f46a29b1b97ea787b7b1ccac91444e6b88b1d46d467aca914b658719b25081"
EXPECTED = dict(total=5, uniqueIps=3, topPath="/a")


def record(task):
    row = load(ROOT / f"{task}-first.json")
    expected = dict(task=task, source="Pi Coding Agent", pi="0.74.2", model="glm-5.3-flash",
                    provider="zai-coding-cn", cliExit=0, stop="stop",
                    promptSha256=sha256(task_for(task).encode()).hexdigest())
    if task == "files":
        expected.update(tools=["read_access_log", "write_report_json"], paired=True, turns=3)
    else:
        expected.update(toolCalls=0)
    same({k: row[k] for k in expected}, expected, f"{task} capture metadata")
    if task == "log":
        need(row.get("failure") == "not_strict_json" and "output" not in row
             and "fencedObject" not in row, "missing text failure or unexpected answer")
    else:
        need("failure" not in row and type(row["output"]) is dict, f"{task} delivery")
    return row


def review():
    record("review")
    same(EXERCISE["cases"]()[0], (ROOT / "exercise.txt").read_text("utf8"), "review prompt")
    result = EXERCISE["grade"](ROOT / "review-first.json")
    same(result, dict(DSH=dict(matched=14, n=14, differences={}),
                      mutation=dict(matched=3, n=4, differences={"R03": dict(expected="HOLD", actual="VSU")}),
                      unexpectedKeys=[]), "first review differences")
    print("Review 14/14 observed, 3/4 synthetic. R03 returned VSU instead of HOLD.")


def checks(log, obj):
    # Restricted to the two archived examples. No general suite interpreter.
    fields = [obj.get(key) == value for key, value in EXPECTED.items()]
    return fields + [b"10.0.0.2 GET /b 200" in log, sha256(log).hexdigest() == LOG_SHA, obj == EXPECTED]


def self_test(log):
    for index, key in enumerate(EXPECTED):
        bad = dict(EXPECTED)
        del bad[key]
        flags = [True] * 5 + [False]
        flags[index] = False
        same(checks(log, bad), flags, f"missing {key}")
    same(checks(log + b" ", EXPECTED), [True] * 4 + [False, True], "changed bytes")
    same(checks(log.replace(b"/b", b"/c"), EXPECTED), [True] * 3 + [False, False, True], "lost line")
    same(checks(log, dict(EXPECTED, generatedBy="demo")), [True] * 5 + [False], "extra key")


def logs():
    record("log")
    print("Text delivery recorded as not_strict_json. Original response unavailable.")
    files = record("files")
    log = (ROOT / "access.log").read_bytes()
    report = ROOT / "files-first.report.json"
    same(files["inputSha256"], sha256(log).hexdigest(), "input bytes")
    same(files["reportSha256"], sha256(report.read_bytes()).hexdigest(), "report bytes")
    rows = [line.split() for line in log.decode().splitlines() if line.strip()]
    paths = Counter(path for _, _, path, _ in rows)
    expected = dict(total=len(rows), uniqueIps=len({r[0] for r in rows}),
                    topPath=min(paths, key=lambda p: (-paths[p], p)))
    same(expected, EXPECTED, "log counts")
    obj = load(report)
    same(obj, files["output"], "saved report")
    same(obj, expected, "report vs log")
    self_test(log)
    results = []
    for name, value in [("Pi output", obj), ("synthetic extra key", dict(obj, generatedBy="demo"))]:
        passed = checks(log, value)
        results.append(dict(variant=name, original=sum(passed[:5]), withObject=sum(passed), passed=passed))
    need(all(results[0]["passed"]), "original delivery or log changed")
    same(results, load(ROOT / "checks.json"), "validator breakdown")
    for row in results:
        print(f"{row['variant']} {row['original']}/5, with object {row['withObject']}/6")


if __name__ == "__main__":
    review()
    logs()
