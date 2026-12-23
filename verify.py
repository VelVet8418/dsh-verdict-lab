"""Offline check of the published captures. Never installs packages or calls a model."""
from pathlib import Path
from hashlib import sha256
import json
import argparse
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

BASE = Path(__file__).resolve().parent


def require(ok, cause):
    if not ok:
        raise ValueError(cause)


def read(name):
    return json.loads((BASE / name).read_text(encoding="utf-8"))


def invoke(command):
    result = subprocess.run(command, cwd=BASE, capture_output=True, encoding="utf-8",
                            errors="replace", timeout=120)
    if result.returncode:
        raise SystemExit(f"{command[-1]} exited {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def python(script, *args):
    return invoke([sys.executable, "-I", "-B", "-S", "-X", "utf8", script, *args]).splitlines()


def js_checks(node, major):
    entries = ["kit/test_evidence.mjs", "trip-card/test.mjs", "windows-text/verify.mjs"]
    if major >= 24:
        entries.extend(["benchmarks/frames/check.mjs", "benchmarks/burst/test.mjs"])
    for entry in entries:
        print(invoke([node, entry]))
    if major < 24:
        print("Node <24. Skipped frame, burst and resolver tests. Archived checks are included above.")
        return
    # portable.mjs writes directories and a receipt beside itself. Keep the checkout unchanged.
    with TemporaryDirectory(prefix="dsh-lab-") as directory:
        source = BASE / "benchmarks/resolver"
        for filename in ("portable.mjs", "original-count.mjs", "candidate-count.mjs",
                         "published-count.mjs", "reuse-real-dir.patch", "compile-resolution-test.patch"):
            shutil.copyfile(source / filename, Path(directory) / filename)
        print(invoke([node, str(Path(directory) / "portable.mjs")]).splitlines()[0])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--python-only", action="store_true", help="skip optional Node tests")
    modes.add_argument("--require-node24", action="store_true", help="fail if Node 24+ is unavailable")
    args = cli.parse_args()
    node = None if args.python_only else shutil.which("node")
    major = int(invoke([node, "--version"]).strip().lstrip("v").split(".")[0]) if node else 0
    require(not args.require_node24 or major >= 24, "Node 24+ required for all optional local tests")
    require(sys.version_info >= (3, 12), "Python 3.12+")
    for version in ("direct", "rc2", "rc4"):
        line = python("kit/score.py", f"kit/records/{version}.json")[-1]
        print(version, line)
    print(*python("kit/test_score.py"), sep="\n")
    for row in python("kit/grid.py"):
        print(row)
    print(*python("blind/offline_checks.py"), sep="\n")
    print(*python("blind/followup/check.py"), sep="\n")
    print(*python("blind/tool-bench/check.py"), sep="\n")
    print(*python("first-use/check.py"), sep="\n")
    skill = read("skills/results.json")
    require(len(skill["rows"]) == skill["passed"] == skill["total"] == 12 and all(r["ok"] is True for r in skill["rows"]),
            "skill record mismatch")
    require(sha256((BASE / "kit/vendor/mock.ts").read_bytes()).hexdigest() ==
            "58d1e7552c6789a8e4d400d1ca2d18c3018ae8555f4569f93fa601358b3863f2", "mock bytes changed")
    print(*python("research/audit_timings.py"), sep="\n")
    print(*python("demo/build.py", "--check"), sep="\n")
    for check in ("check_host.py", "check_diagnostics.py", "check_paired.py", "check_assets.py",
                  "boot/check.py", "burst/check.py", "linux/check.py", "matrix/check.py",
                  "retry-pairs/check.py", "retry-admission/check.py", "peer/test_receipt.py"):
        output = python("benchmarks/" + check)
        print(*(output or [check + " passed"]), sep="\n")
    print(*python("benchmarks/build.py", "--check"), sep="\n")
    if node:
        js_checks(node, major)
    else:
        print("Skipped optional Node checks.")
    print("Offline checks passed. No DSH, model, account, network or fresh host timing used.")


if __name__ == "__main__":
    main()
