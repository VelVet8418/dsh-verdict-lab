"""Generate two test-oracle exercises without exposing the expected labels in the prompts."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent
SOURCE = runpy.run_path(str(ROOT.parent / "exercise.py"))
AUDIT = SOURCE["SCORE"]
DATA = SOURCE["DATA"]
PROMPT = SOURCE["GUIDE"] + """
本组只含行程命令。echoes 必须是从 2 到 requests（含）之间严格递增的非空整数数组。调用 ID 与结果 ID 都必须是非空字符串且完全相同。
"""
FIELDS = "dshExit finalCount finalReason toolStatus callCount returnCount callId resultId requests echoes nativeExit truncated exactOutput".split()
CHANGES = {
    "complete": {},
    "missing-final": dict(finalCount=0, finalReason=None),
    "extra-final": dict(finalCount=2),
    "wrong-stop": dict(finalReason="max-tokens"),
    "wrong-call": dict(resultId="other-call"),
    "duplicate-echo": dict(echoes=[3, 3]),
    "missing-exit": dict(nativeExit=None),
    "failed-tool": dict(toolStatus="failed"),
    "partial": dict(truncated=True, exactOutput=False),
    "mismatched-exit": dict(nativeExit=0),
    "extra-result": dict(returnCount=2),
    "process-error": dict(dshExit=1),
    "missing-echo": dict(echoes=[]),
    "wrong-output": dict(exactOutput=False),
}
SETS = {
    "A": [
        ("C", "complete"), ("D", "wrong-stop"), ("B", "missing-final"), ("A", "wrong-call"),
        ("B", "complete"), ("C", "duplicate-echo"), ("D", "missing-exit"), ("A", "complete"),
        ("C", "failed-tool"), ("A", "extra-final"), ("B", "partial"), ("D", "complete"),
    ],
    "B": [
        ("Cmissing", "missing-echo"), ("Cboth", "complete"), ("D1059", "extra-result"), ("C001", "complete"),
        ("Cboth", "mismatched-exit"), ("B78", "missing-final"), ("Cmissing", "complete"), ("C001", "wrong-output"),
        ("D1059", "complete"), ("Cboth", "process-error"), ("C001", "extra-final"), ("Cmissing", "missing-final"),
    ],
}


def cases(group):
    """Return the exact prompt and local oracle for one group of labeled assertions."""
    items = {}
    lines = []
    for i, (source, kind) in enumerate(SETS[group], 1):
        case_id = f"{group}{i:02d}"
        data = deepcopy(DATA)
        entry = next(row for row in data["results"] if row["id"] == source)
        entry.update(CHANGES[kind])
        if kind == "complete":
            report = AUDIT["audit"](data)[source]
            expected = "".join(report["states"][key][0] for key in AUDIT["TRIP"][:3])
        else:
            try:
                AUDIT["audit"](data)
            except AUDIT["EvidenceError"]:
                expected = "HOLD"
            else:
                raise ValueError(f"mutation did not fail independent audit for {case_id}")
        row = {k: entry[k] for k in FIELDS}
        row["report"] = {k: entry["evidence"][k] for k in ("kind", "states", "runValid", "reportExit")}
        lines.append(case_id + " " + json.dumps(row, separators=(",", ":")))
        items[case_id] = dict(kind=kind, record=row, expected=expected)
    return PROMPT + "\n".join(lines), items


def fingerprint(group):
    return sha256(cases(group)[0].encode()).hexdigest()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", choices=SETS, help="Print one student exercise without answers")
    args = parser.parse_args()
    if args.prompt:
        print(cases(args.prompt)[0], end="")
    else:
        for group in SETS:
            print(group, fingerprint(group))
