"""Offline check of the published captures. Never installs packages or calls a model."""
from pathlib import Path
from hashlib import sha256
import json
import runpy
import shutil
import subprocess
import sys

BASE = Path(__file__).resolve().parent


def require(ok, cause):
    if not ok:
        raise ValueError(cause)


def read(name):
    return json.loads((BASE / name).read_text(encoding="utf-8"))


def python(script, *args):
    p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", script, *args], cwd=BASE,
                       check=True, capture_output=True, encoding="utf-8", timeout=90)
    return p.stdout.strip().splitlines()


def main():
    require(sys.version_info >= (3, 12), "Python 3.12+")
    for version in ("direct", "rc2", "rc4"):
        line = python("kit/score.py", f"kit/records/{version}.json")[-1]
        print(version, line)
    print(*python("kit/test_score.py"), sep="\n")
    for row in python("kit/grid.py"):
        print(row)
    x = runpy.run_path(str(BASE / "blind/exercise.py"))
    require(x["cases"]()[0] == (BASE / "blind/exercise.txt").read_text(encoding="utf-8"), "review text changed")
    result = x["grade"](BASE / "blind/review-first.json")
    require(result == {"DSH":{"matched":14,"n":14,"differences":{}},
                       "mutation":{"matched":3,"n":4,"differences":{"R03":{"expected":"HOLD","actual":"VSU"}}},
                       "unexpectedKeys":[]}, "model differences changed")
    print("Pi review: 14/14 on projected examples, 3/4 on mutations. Missing final (R03) was missed.")
    files = read("blind/files-first.json")
    for path, field in [("access.log", "inputSha256"), ("files-first.report.json", "reportSha256")]:
        require(sha256((BASE / "blind" / path).read_bytes()).hexdigest() == files[field], "file hash changed")
    require(read("blind/files-first.report.json") == files["output"] == {"total":5,"uniqueIps":3,"topPath":"/a"},
            "report file mismatch")
    require(read("blind/log-first.json").get("failure") == "not_strict_json", "first attempt not retained")
    require(read("blind/checks.json")[1]["passed"] == [True]*5+[False], "control changed")
    print("Pi log exercise: text parse failed; limited file task matched. An extra field defeats the original five checks.")
    skill = read("skills/results.json")
    require(len(skill["rows"]) == skill["passed"] == skill["total"] == 12 and all(r["ok"] is True for r in skill["rows"]),
            "skill record mismatch")
    require(sha256((BASE / "kit/vendor/mock.ts").read_bytes()).hexdigest() ==
            "58d1e7552c6789a8e4d400d1ca2d18c3018ae8555f4569f93fa601358b3863f2", "mock bytes changed")
    print(*python("research/audit_timings.py"), sep="\n")
    print(*python("demo/build.py", "--check"), sep="\n")
    if shutil.which("node"):
        for entry in ("kit/test_evidence.mjs", "trip-card/test.mjs", "windows-text/verify.mjs"):
            result = subprocess.run(["node", entry], cwd=BASE, check=True, capture_output=True, encoding="utf-8", timeout=60)
            print(result.stdout.strip())
    else:
        print("Node missing. Skipped JS parser, plugin and encoding unit checks.")
    print("Offline evidence checked. No DSH, model, account, network or fresh benchmark used.")


if __name__ == "__main__":
    main()
