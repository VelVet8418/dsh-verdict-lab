"""Offline verifier for this finite fixture set. It never runs shell commands."""
import argparse
from datetime import time
from decimal import Decimal
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
SOURCE = "9e7a0955611d0ce6ad198b8b750cbb90ee1d120b"
CITE = "41901a0614ffc6d47b5c9cf0420be3de99465ad9"
BASE = "A B C D B78 C79 D1059 C001 A1100 Cmissing Cboth invalid T3-11 T1-99 T4-01 long".split()
SILENT = ("noTool", "maxTokens")
S, V, U, N = "SATISFIED", "VIOLATED", "UNDECIDABLE", "NOT_APPLICABLE"
TRIP = "budget_total temporal_consistency transit_feasibility opening_hours logical_consistency budget_conformance".split()
ALLOWED_SHELLS = ("clean", "two_type_errors")


class EvidenceError(ValueError):
    pass


def need(ok, why):
    if not ok:
        raise EvidenceError(why)


def unique(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, "duplicate JSON key")
        result[k] = v
    return result


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda _: need(False, "non-finite JSON number"))


def canonical(obj):
    # Fixtures have only integer JSON numbers. Prices are strings.
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return sha256(canonical(obj).encode("utf-8")).hexdigest()


def same(actual, expected, why):
    # Python otherwise accepts True == 1 and 0.0 == 0.
    need(canonical(actual) == canonical(expected), why)


def minute(stamp):
    x = time.fromisoformat(stamp)
    return x.hour * 60 + x.minute


def oracle(plan):
    """For these one-day fixtures only. Quantities are independent of report text."""
    events = plan["activities"]
    need(plan["days"] == 1 and all(v["day"] == 1 for v in events), "fixture scope")
    need(len(set(v["poi_name"] for v in events)) == len(events), "unexpected duplicate visit")
    cap = Decimal(plan["budget"]["amount"])
    fares = [v["cost"] for v in events if "cost" in v]
    need(plan["budget"]["currency"] == "CNY" and all(
        v["currency"] == "CNY" and Decimal(v["amount"]) >= 0 for v in fares), "fare scope")
    subtotal = sum((Decimal(v["amount"]) for v in fares), Decimal(0))
    missing = len(fares) != len(events)
    budget = V if subtotal > cap else U if missing else S
    spans = [(minute(v["start"]), minute(v["end"])) for v in events if "start" in v]
    need(all(a < b for a, b in spans), "invalid span")
    full = len(spans) == len(events)
    overlap = max([0] + [min(b, d) - max(a, c) for (a, b), (c, d) in combinations(spans, 2)]) if full else None
    timing = U if not full else V if overlap else S
    logic = U if not full else V if len(set(spans)) < len(spans) else S
    states = dict(zip(TRIP, (budget, timing, U, U, logic, N)))
    return dict(states=states, known=str(subtotal), limit=str(cap), minutes=overlap,
                lowerBound=missing, exit=int(V in states.values()))


def reference(case_id, pins):
    fixture = "B" if case_id in SILENT else case_id
    pinned = pins[fixture]
    if fixture.startswith("T"):
        src = [CITE, fixture]
        label = {"T3-11": "KILL", "T4-01": "FIX", "T1-99": None}[fixture]
        data = dict(kind="ledger" if label else "no_such_claim", claim=fixture, verdict=label)
        if label:
            data["reportPin"] = pinned["reportPin"]
        status = int(label is None)
        verdict = dict(kind=data["kind"], claim=fixture, verdict=label)
    else:
        src = load(ROOT / "project" / (fixture + ".json"))
        if fixture == "invalid":
            same(src, {}, "expected an empty object")
            data, status, verdict = dict(kind="invalid_input", report=None), 64, dict(kind="invalid_input")
        else:
            facts = oracle(src)
            status = facts["exit"]
            data = dict(kind="trip", plan=pinned["plan"], rule=pinned["rule"], reportPin=pinned["reportPin"],
                        sources=pinned["sources"], states=facts["states"], known=facts["known"], limit=facts["limit"],
                        reportExit=status, runValid=True, lostFields=[])
            verdict = dict(kind="trip", **facts)
    same(digest(src), pinned["input"], "local fixture changed; review evidence before changing pins")
    return dict(id=case_id, input=pinned["input"], directExit=status, evidence=data), verdict


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def session(row, *, calls, body, ended=True, cut=False):
    want = dict(dshExit=0 if ended else 1, finalCount=1, finalReason="completed" if ended else "max-tokens",
                lastEventIsFinal=True, finalMarker=True, sameSession=True, errors=0, badLines=0,
                catalog=True, injected=body, callCount=calls, returnCount=calls, truncated=cut, otherCut=False, interrupted=False)
    same({k: row[k] for k in want}, want, "unexpected session, skill, event count, final or truncation")
    need(integer(row["requests"], 1), "missing request count")
    return set(want) | {"requests"}


def tool(row, shell):
    need(shell in ALLOWED_SHELLS, "unknown control stderr")
    want = dict(tool="pwsh", toolStatus="completed", toolError=False, ordered=True, commandMatched=True,
                shell=shell, conflicts=[])
    same({k: row[k] for k in want}, want, "shell, command, result, ordering or echo conflict")
    cid = row["callId"]
    need(type(cid) is str and cid.strip() and row["resultId"] == cid, "unpaired callId")
    seq = row["echoes"]
    need(type(seq) is list and seq and all(integer(i, 2) and i <= row["requests"] for i in seq)
         and seq == sorted(set(seq)), "missing, repeated or reordered result echoes")
    return set(want) | {"callId", "resultId", "echoes"}


def controls(data):
    for key in ("discovery", "control"):
        row = data[key]
        with_tool = key == "control"
        need(row["id"] == key, "wrong control")
        keys = session(row, calls=int(with_tool), body=False)
        if with_tool:
            keys |= tool(row, row["shell"])
        need(set(row) == keys | {"id"}, "unexpected control field")
    return data["control"]["shell"]


def check_case(row, pins, live, shell):
    key = row["id"]
    direct, verdict = reference(key, pins)
    keys = set(direct)
    same({k: row[k] for k in direct}, direct, "independent result, input or report differs")
    if not live:
        need(set(row) == keys, "unexpected direct fields")
        return verdict
    silent, cut = key in SILENT, key == "long"
    keys |= session(row, calls=int(not silent), body=True, ended=key != "maxTokens", cut=cut)
    if silent:
        need(set(row) == keys, "unexpected command evidence")
        return dict(kind="indeterminate", reason="no_tool" if key == "noTool" else "max_tokens")
    keys |= tool(row, shell)
    code = direct["directExit"]
    expected = dict(nativeExit=None if cut else code, pwshExitMarker=code if code and not cut else None,
                    exactOutput=not cut, prefixMatched=True)
    same({k: row[k] for k in expected}, expected, "missing/mismatched command exit or incomplete output")
    size, target = row["projectedBytes"], row["expectedBytes"]
    need(integer(size, 1) and integer(target, 1) and (size < target if cut else size == target), "output length")
    need(integer(row["rawBytes"], 1) and size <= row["rawBytes"] <= 8192, "raw string size")
    if cut:
        same(row["rawBytes"], 8192, "string cap not reproduced")
    expected_length = pins[key]["byteLengths"][shell]
    same([size, target], expected_length, "unexpected normalized lengths")
    need(set(row) == keys | set(expected) | {"projectedBytes", "expectedBytes", "rawBytes"}, "unexpected fields")
    return dict(kind="indeterminate", reason="jsonl_truncated") if cut else verdict


def audit(data):
    want = dict(format=4, source=SOURCE, citeRef=CITE, os="win32", tripverify="0.3.0")
    same({k: data[k] for k in want}, want, "capture version mismatch")
    need(set(data) == set(want) | {"runtime", "node", "python", "pydantic", "mode", "discovery", "control", "results"},
         "missing or unexpected metadata")
    need(re.fullmatch(r"v24\.\d+\.\d+", data["node"]) and re.fullmatch(r"3\.(?:1[2-9]|[2-9]\d)\.\d+", data["python"])
         and re.fullmatch(r"2\.\d+\.\d+", data["pydantic"]), "expected Node 24, Python 3.12+, Pydantic 2")
    need(data["mode"] in ("--direct", "--all"), "unscored subset")
    live = data["mode"] == "--all"
    if live:
        need(data["runtime"] in ("0.3.0-rc.2", "0.3.0-rc.4"), "unexpected DSH version")
        shell = controls(data)
    else:
        shell = None
        need(all(data[k] is None for k in ["runtime", "discovery", "control"]), "invalid direct controls")
    rows = data["results"]
    names = BASE + list(SILENT) if live else BASE
    need(type(rows) is list and len(rows) == len(names) and {r["id"] for r in rows} == set(names),
         "missing, duplicate or unexpected cases")
    pins = load(ROOT / "data" / "pins.json")
    need(set(pins) == set(BASE), "pin set mismatch")
    outcomes = {}
    for row in rows:
        try:
            outcomes[row["id"]] = check_case(row, pins, live, shell)
        except (KeyError, TypeError, ValueError) as e:
            raise EvidenceError(f"{row['id']}: {e}") from e
    return outcomes


def describe(item):
    if item["kind"] == "trip":
        states = [item["states"][k][0] for k in TRIP[:3]]
        amount = (">=" if item["lowerBound"] else "=") + item["known"]
        duration = item["minutes"] if item["minutes"] is not None else "?"
        return f"budget/time/transit={'/'.join(states)} cost{amount} cap={item['limit']} overlap={duration}min"
    if item["kind"] == "ledger":
        return f"ledger {item['claim']} {item['verdict']}"
    if item["kind"] == "indeterminate":
        return f"INDETERMINATE ({item['reason']})"
    return "NO REPORT (" + item["kind"] + ")"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", nargs="?", type=Path, default=ROOT / "records" / "rc4.json")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        data = load(args.capture)
        checked = audit(data)
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as e:
        print(f"INDETERMINATE: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(canonical(checked))
        return 0
    print(data["runtime"] or "DIRECT ONLY", "| saved evidence | S=satisfied V=violated U=undecidable")
    for key, item in checked.items():
        print(f"{key:10} {describe(item)}")
    print("Saved projection matched expected checks. Scoring exit 0 does not certify a trip.")
    if data["mode"] == "--all":
        print("2 setup checks | 13 interpretable reports | 2 expected no-report cases | 3 indeterminate controls")
    else:
        print("16 independent commands | 14 reports | 2 expected no-report cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
