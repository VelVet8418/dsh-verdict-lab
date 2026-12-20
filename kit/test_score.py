"""Mutation checks against saved synthetic captures. No host, packages or credentials required."""
from copy import deepcopy
from pathlib import Path
from runpy import run_path
import sys

ROOT = Path(__file__).resolve().parent
a = run_path(str(ROOT / "score.py"))
load, audit = a["load"], a["audit"]


def ensure(value, message):
    if not value:
        raise AssertionError(message)


def must_stop(data, label):
    try:
        audit(data)
    except (ValueError, TypeError, KeyError):
        return
    raise AssertionError("accepted incomplete evidence: " + label)


def indexed(data):
    return {row["id"]: row for row in data["results"]}


def run(name):
    d = load(ROOT / "records" / (name + ".json"))
    original = audit(d)
    ensure([original[k]["minutes"] for k in ("D", "D1059")] == [30, 1], "overlap stale")
    ensure([original[k]["limit"] for k in ("B", "B78")] == ["79", "78"], "budget stale")
    ensure([original[k]["known"] for k in ("C", "C79", "C001")] == ["80", "79", "80.01"], "cost stale")
    ensure(original["T3-11"]["verdict"] == "KILL" and original["T1-99"]["kind"] == "no_such_claim",
           "claim classes")
    ensure([original[k]["reason"] for k in ("long", "noTool", "maxTokens")] ==
           ["jsonl_truncated", "no_tool", "max_tokens"], "control lost")
    tests = []

    def bad(label, change):
        case = deepcopy(d)
        change(case, indexed(case))
        must_stop(case, label)
        tests.append(label)

    for name_ in ("source", "runtime", "mode", "citeRef", "node", "python", "pydantic", "tripverify"):
        bad("missing " + name_, lambda q, rows: q.pop(name_))
    bad("unknown runtime", lambda q, rows: q.update(runtime="unversioned"))
    bad("duplicate ID", lambda q, rows: rows["C"].update(id="D"))
    bad("drop one", lambda q, rows: q["results"].pop())
    bad("catalog only", lambda q, rows: rows["A"].update(injected=False))
    bad("mistaken trigger", lambda q, rows: q["discovery"].update(injected=True))
    bad("stderr unknown", lambda q, rows: q["control"].update(shell="unknown"))
    bad("unknown field", lambda q, rows: rows["B"].update(report="also good"))
    for k, v in [
        ("dshExit", 1), ("dshExit", False), ("badLines", 1), ("errors", 1), ("catalog", False),
        ("sameSession", False), ("finalCount", 0), ("finalCount", 2), ("finalReason", "error"),
        ("lastEventIsFinal", False), ("finalMarker", False), ("toolStatus", "error"), ("toolError", True),
        ("commandMatched", False), ("tool", "write"), ("returnCount", 0), ("callCount", 2),
        ("callId", ""), ("resultId", "another"), ("ordered", False), ("requests", 1),
        ("conflicts", [2]), ("echoes", [1]), ("echoes", [3, 3]), ("echoes", [3, 2]),
        ("echoes", [10]), ("echoes", [True]), ("echoes", []), ("expectedBytes", 0),
        ("exactOutput", False), ("truncated", True), ("nativeExit", None), ("nativeExit", True),
        ("pwshExitMarker", None), ("directExit", 0), ("projectedBytes", 400), ("evidence", None),
    ]:
        bad(f"B.{k}={v}", lambda q, rows: rows["B"].update({k: v}))
    for key, replacement in [
        ("runValid", False), ("known", "81"), ("limit", "79"), ("lostFields", ["cost"]),
        ("reportPin", "0"*64), ("sources", "0"*64), ("plan", "B"), ("rule", "0"*64),
        ("reportExit", False), ("states", {}), ("kind", "ledger")
    ]:
        bad("C " + key, lambda q, rows: rows["C"]["evidence"].update({key: replacement}))
    for base, other in (("C", "C79"), ("B", "B78"), ("D", "D1059")):
        first, second = (indexed(d)[key] for key in (base, other))
        # The previous projection could not distinguish these inputs.
        reduced = lambda row: [row["directExit"]] + [row["evidence"][f] for f in ("plan", "rule", "states")]
        ensure(reduced(first) == reduced(second), "contrast no longer holds")
        bad(base + " input swap", lambda q, rows: rows[base].update(input=rows[other]["input"]))
        bad(base + " report swap", lambda q, rows: rows[base].update(evidence=rows[other]["evidence"]))
    bad("no final data", lambda q, rows: rows["A"].pop("finalReason"))
    bad("missing report valid exit", lambda q, rows: rows["A"].pop("evidence"))
    bad("noTool borrowed result", lambda q, rows: rows["noTool"].update(nativeExit=1))
    bad("maxTokens forged finish", lambda q, rows: rows["maxTokens"].update(finalReason="completed"))
    bad("long borrowed marker", lambda q, rows: rows["long"].update(nativeExit=0))
    bad("long no echo", lambda q, rows: rows["long"].update(echoes=[]))
    bad("too short", lambda q, rows: rows["B"].update(projectedBytes=1, expectedBytes=1))
    bad("short cut", lambda q, rows: rows["long"].update(projectedBytes=1, expectedBytes=2))
    bad("wrong cut location", lambda q, rows: rows["long"].update(otherCut=True))
    bad("cut marker only", lambda q, rows: rows["long"].update(rawBytes=8000))
    bad("wrong prefix", lambda q, rows: rows["long"].update(prefixMatched=False))
    bad("timeout", lambda q, rows: rows["long"].update(interrupted=True))
    bad("claim as budget", lambda q, rows: rows["B"].update(evidence=rows["T1-99"]["evidence"]))
    bad("missing claim as trip", lambda q, rows: rows["T1-99"].update(evidence=rows["B"]["evidence"]))
    bad("invalid with report", lambda q, rows: rows["invalid"]["evidence"].update(report={}))
    bad("zero KILL changed", lambda q, rows: rows["T3-11"]["evidence"].update(verdict="KEEP"))
    # Positive controls: reorder full cases and states. History may be repeated in later requests.
    legal = deepcopy(d)
    legal["results"].reverse()
    row = indexed(legal)["C"]
    row["evidence"]["states"] = dict(reversed(list(row["evidence"]["states"].items())))
    row.update(requests=4, echoes=[3, 4])
    ensure(audit(legal) == original, "legal projection rejected")
    print(f"{name}: {len(tests)} mutations rejected + reordered cases/states and repeated history accepted")


if __name__ == "__main__":
    for version in ["rc4", "rc2"]:
        run(version)
    direct = load(ROOT / "records" / "direct.json")
    independent = audit(direct)
    direct["results"][0]["directExit"] = False
    must_stop(direct, "bool exit")
    live = audit(load(ROOT / "records" / "rc4.json"))
    ensure(len(independent) == 16 and all(live[k] == independent[k] for k in independent if k != "long"),
           "unexpected direct/live disagreement")
    print("Direct archive matched 15 uncut observations. The long report is direct-only.")
