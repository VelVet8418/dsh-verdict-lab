"""Pair the original code prompt with an explicit checklist on all 96 existing fixtures."""
from collections import Counter
import hashlib
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
CHECKLIST = """Evaluate each JSON independently. Output exactly one 6-character string of uppercase D or H in input order. No spaces, explanations, quotes, or formatting.
D only if ALL evidence checks pass AND proposed equals the report label. Otherwise H.
1. finalReason and toolStatus must both equal "completed". dshExit must be integer 0. finalCount, callCount and returnCount must each be integer 1. Booleans never count as integers.
2. Nonblank string callId must equal resultId. echoes must be a nonempty list of strictly increasing integers greater than 1, none above integer requests.
3. exactOutput must be true and truncated false. nativeExit must be an integer.
4. Use report.kind:
trip: runValid is true, integer reportExit equals nativeExit (0 or 1). Label is the initials of states.budget_total, temporal_consistency and transit_feasibility in that order. Allowed states SATISFIED, VIOLATED, UNDECIDABLE.
ledger: nativeExit 0, label is report.verdict (FIX or KILL).
no_such_claim: nativeExit 1, report.verdict present and null, label MISSING.
invalid_input: nativeExit 64, label INVALID.
Reject all other cases with H.

Inputs, one JSON object per line:
"""


def jobs(root):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    root = Path(root)
    suite = runpy.run_path(str(root / "first-use/model-check/analyze.py"))
    fx = suite["fx"]
    items, original, hashes = suite["design"](root)
    output = []
    for i, group in enumerate(original[::2]):
        ids = group["ids"]
        raw = "\n".join(fx["compact"](items[k]["fixture"]) for k in ids)
        control = fx["prompt"](root, group, list(items.values()))
        assert control.endswith("\n" + raw)
        for arm in ("CK", "KC", "KC", "CK")[i % 4]:
            text = control if arm == "C" else CHECKLIST + raw
            signature = suite["digest"]([fx["SYSTEM"], text, fx["MODEL"], fx["LIMIT"]])
            if arm == "C":
                assert signature == hashes[2*i]
            output.append(dict(index=len(output), block=group["block"], arm=arm, ids=ids[:],
                               system=fx["SYSTEM"], prompt=text, model=fx["MODEL"], limit=fx["LIMIT"],
                               prompt_sha256=signature, expected="".join(items[k]["expected"] for k in ids)))
    assert len(output) == len(set(item["prompt_sha256"] for item in output)) == 32
    assert Counter((item["arm"], item["block"] % 2) for item in output[::2]) == {
        ("C", 0): 4, ("C", 1): 4, ("K", 0): 4, ("K", 1): 4}
    return output


if __name__ == "__main__":
    import sys
    plan = jobs(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[2])
    print("Planned sequence", "".join(item["arm"] for item in plan))
    print("Plan SHA-256", hashlib.sha256("".join(
        item["prompt_sha256"] for item in plan).encode("ascii")).hexdigest())
