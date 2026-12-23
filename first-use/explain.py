"""Explain queue outcomes for the 14 decoded first-use examples.

In dispatch.py a dash means the evidence checks passed. The proposal may
still conflict with the report, or the caller may already have chosen HOLD.
Run python -I -B -S -X utf8 first-use/explain.py L47 from the repository root.
Omit the ID to see all receipts. This tool never substitutes a new proposal.
"""
import argparse
import json
from pathlib import Path
import runpy


def explain(case, dispatch):
    row, proposed = case["row"], case["proposed"]
    api = dispatch["API"]
    failed = api["veto"](row)
    queued = dispatch["decide"](row, proposed)
    if failed is not None:
        reason = "evidence failed at " + failed
    elif proposed == "HOLD":
        reason = "caller chose HOLD"
    elif api["guard"](row, proposed) == "HOLD":
        reason = "proposal format rejected"
    elif queued == "HOLD":
        reason = f"proposal {proposed} conflicts with report {dispatch['domain'](row)}"
    else:
        reason = "report supports the original proposal"
    return queued, reason


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", help="receipt ID, e.g. L47")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    folder = args.root.resolve() / "first-use"
    dispatch = runpy.run_path(str(folder / "dispatch.py"))
    cases = json.loads((folder / "cases.json").read_bytes())
    if args.case is not None:
        cases = [c for c in cases if c["id"] == args.case]
        if not cases:
            parser.error("unknown receipt ID")
    for case in cases:
        queued, reason = explain(case, dispatch)
        print(f"{case['id']}  {queued:<7} {reason}")


if __name__ == "__main__":
    main()
