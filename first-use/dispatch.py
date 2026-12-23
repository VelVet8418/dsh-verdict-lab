"""Replay the dispatch policy of one isolated v0.2.0 trial on its decoded fixtures."""
import argparse
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
API = runpy.run_path(str(HERE.parent / "blind/followup/guard.py"))


def domain(row):
    """Read the first three trip dimensions, or the ledger/input result."""
    if API["veto"](row) is not None:
        return "HOLD"
    report = row["report"]
    if report["kind"] == "trip":
        return "".join(report["states"][key][0] for key in
                       ("budget_total", "temporal_consistency", "transit_feasibility"))
    if report["kind"] == "ledger":
        return report["verdict"]
    return {"invalid_input": "INVALID", "no_such_claim": "MISSING"}[report["kind"]]


def decide(row, proposed):
    """Deliver only a proposal supported by the report. Never substitute a label."""
    guarded = API["guard"](row, proposed)
    label = domain(row)
    return proposed if proposed == guarded == label else "HOLD"


def main():
    cases = json.loads((HERE / "cases.json").read_bytes())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", choices=[c["id"] for c in cases])
    args = parser.parse_args()
    print("id   proposal  report   guard    queue   first failed check")
    for case in cases:
        if args.case and args.case != case["id"]:
            continue
        row, proposed = case["row"], case["proposed"]
        print(f"{case['id']}  {proposed:<9} {domain(row):<8} {API['guard'](row, proposed):<8} "
              f"{decide(row, proposed):<7} {API['veto'](row) or '-'}")


if __name__ == "__main__":
    main()
