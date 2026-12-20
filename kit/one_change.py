"""Change only the second ticket in C from 0 to 0.01 CNY, without editing a fixture."""
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
FIELDS = ("budget_total", "temporal_consistency", "transit_feasibility")


def read_case(directory, plan):
    (directory / "C.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    run = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-m", "tripverify.cli",
                          "verify", "C.json", "--format", "json"],
                         cwd=directory, capture_output=True, timeout=45, encoding="utf-8")
    report = json.loads(run.stdout)
    states = {v["constraint_id"]: v["state"] for v in report["verdicts"]}
    if (run.stderr or report["aggregation"]["run_valid"] is not True or report["lost_fields"]
            or len(states) != len(report["verdicts"]) or report["exit_code"] != run.returncode
            or run.returncode != int("VIOLATED" in states.values())):
        raise ValueError("incomplete report")
    return (run.returncode, *(states[key] for key in FIELDS))


def main():
    if sys.version_info < (3, 12) or version("tripverify") != "0.3.0":
        raise ValueError("requires Python 3.12+ and tripverify==0.3.0")
    plan = json.loads((HERE / "project/C.json").read_text(encoding="utf-8"))
    ticket = plan["activities"][1]["cost"]
    if ticket != {"amount": "0", "currency": "CNY"}:
        raise ValueError("use the supplied C.json")
    with TemporaryDirectory(dir=HERE) as tmp:
        original = read_case(Path(tmp), plan)
        ticket["amount"] = "0.01"
        changed = read_case(Path(tmp), plan)
    print("Python", sys.version.split()[0], "tripverify", version("tripverify"))
    for field, before, after in zip(("exit", *FIELDS), original, changed, strict=True):
        print(field, before, "->", after)
    return int(original != (0, "SATISFIED", "SATISFIED", "UNDECIDABLE")
               or changed != (1, "VIOLATED", "SATISFIED", "UNDECIDABLE"))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, IndexError, ImportError, subprocess.SubprocessError):
        print("无法判定，请核对 Python、tripverify 版本、原始 C.json 和完整输出。")
        sys.exit(2)
