"""Veto unsupported labels on the compact evidence used in the blind exercise."""
import re

COUNTS = ("finalCount", "callCount", "returnCount")


def veto(row):
    """Return the first failed evidence check, or None. Input is a decoded exercise row."""
    if type(row) is not dict:
        return "record"
    if type(row.get("dshExit")) is not int or row["dshExit"] != 0:
        return "process"
    if any(type(row.get(k)) is not int or row[k] != 1 for k in COUNTS):
        return "counts"
    if row.get("finalReason") != "completed" or row.get("toolStatus") != "completed":
        return "completion"
    cid = row.get("callId")
    if type(cid) is not str or not cid.strip() or row.get("resultId") != cid:
        return "pair"
    limit, echoes = row.get("requests"), row.get("echoes")
    if type(limit) is not int or type(echoes) is not list or not echoes:
        return "echoes"
    previous = 1
    for seq in echoes:
        if type(seq) is not int or not previous < seq <= limit:
            return "echoes"
        previous = seq
    if row.get("exactOutput") is not True or row.get("truncated") is not False:
        return "output"
    report, status = row.get("report"), row.get("nativeExit")
    if type(report) is not dict or type(status) is not int:
        return "command"
    kind = report.get("kind")
    if kind == "trip":
        if report.get("runValid") is not True or type(report.get("reportExit")) is not int:
            return "report"
        states = report.get("states")
        if type(states) is not dict or any(
            states.get(field) not in ("SATISFIED", "VIOLATED", "UNDECIDABLE")
            for field in ("budget_total", "temporal_consistency", "transit_feasibility")
        ):
            return "states"
        if status not in (0, 1) or status != report["reportExit"]:
            return "exit"
    elif kind == "invalid_input":
        if status != 64:
            return "exit"
    elif kind == "no_such_claim":
        if status != 1 or "verdict" not in report or report["verdict"] is not None:
            return "claim"
    elif kind == "ledger":
        if status != 0 or report.get("verdict") not in ("FIX", "KILL"):
            return "ledger"
    else:
        return "kind"
    return None


def guard(row, proposed):
    """HOLD on incomplete evidence. Do not infer or correct the proposed domain label."""
    if veto(row) is not None or type(proposed) is not str:
        return "HOLD"
    if not re.fullmatch(r"[SVU]{3}|KILL|FIX|MISSING|INVALID|HOLD", proposed):
        return "HOLD"
    return proposed
