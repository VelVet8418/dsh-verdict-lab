"""New synthetic receipts for one-, two- and six-item checklist predictions."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
ARMS = {"S": 1, "P": 2, "B": 6}
EDITS = [
    "decimal_count", "empty_echoes", "near_id", "wrong_initial", "missing_verdict",
    "unsorted_echoes", "integer_flag", "blank_id", "extra_exit_digit",
    "unknown_state", "report_exit_bool", "space_in_label", "unfinished_final",
    "decimal_requests", "fractional_echo", "report_mismatch", "string_exit", "null_flag",
]


def hash_text(text):
    return sha256(text.encode("utf8")).hexdigest()


def compact(obj):
    return json.dumps(obj, ensure_ascii=True, separators=(",", ":"))


def scramble(value, key):
    if type(value) is dict:
        return {k: scramble(value[k], key+k) for k in sorted(value, key=lambda k: hash_text(key+k))}
    return value


def fresh():
    cases = []
    labels = ["SATISFIED", "VIOLATED", "UNDECIDABLE"]
    for n in range(54):
        edit = EDITS[n % 18]
        seed = "held-" + str(n)
        if edit in ("wrong_initial", "unknown_state", "report_exit_bool", "report_mismatch"):
            kind = "trip"
        elif edit == "missing_verdict":
            kind = "no_such_claim"
        else:
            kind = ["ledger", "no_such_claim", "invalid_input", "trip"][(n + n//18) % 4]
        if kind == "trip":
            names = ["budget_total", "temporal_consistency", "transit_feasibility"]
            states = {k: labels[int(hash_text(seed+k)[:4], 16) % 3] for k in names}
            status = int("VIOLATED" in states.values())
            report = dict(kind=kind, runValid=True, states=states, reportExit=status)
            proposed = "".join(states[k][0] for k in names)
        elif kind == "ledger":
            proposed = ["KILL", "FIX"][(n//4) % 2]
            report, status = dict(kind=kind, verdict=proposed), 0
        elif kind == "no_such_claim":
            report, status, proposed = dict(kind=kind, verdict=None), 1, "MISSING"
        else:
            report, status, proposed = dict(kind=kind), 64, "INVALID"
        cid = "req-" + hash_text(seed)[:9]
        high = 11 + n*5 % 19
        row = dict(dshExit=0, finalCount=1, callCount=1, returnCount=1,
                   finalReason="completed", toolStatus="completed", callId=cid, resultId=cid,
                   requests=high, echoes=[2, high-2, high], exactOutput=True, truncated=False,
                   nativeExit=status, report=report)
        clean = dict(row=row, proposed=proposed)
        other = deepcopy(clean)
        m = other["row"]
        flat = {
            "decimal_count": ("returnCount", 1.0), "empty_echoes": ("echoes", []),
            "near_id": ("resultId", cid[:-1]+("0" if cid[-1] != "0" else "1")),
            "unsorted_echoes": ("echoes", [2, high, high-2]), "integer_flag": ("exactOutput", 1),
            "extra_exit_digit": ("nativeExit", status*10+1 if status else 10),
            "unfinished_final": ("finalReason", "incomplete"), "decimal_requests": ("requests", float(high)),
            "fractional_echo": ("echoes", [2, high-1.5, high]), "string_exit": ("nativeExit", str(status)),
            "null_flag": ("truncated", None),
        }
        if edit in flat:
            field, value = flat[edit]
            m[field] = value
        elif edit == "wrong_initial":
            other["proposed"] = proposed[:2] + {"S":"V", "V":"U", "U":"S"}[proposed[-1]]
        elif edit == "missing_verdict":
            del m["report"]["verdict"]
        elif edit == "blank_id":
            # Preserve equality of the IDs. Only the nonblank condition changes.
            m["callId"] = m["resultId"] = "  "
        elif edit == "unknown_state":
            m["report"]["states"]["transit_feasibility"] = "UNRESOLVED"
        elif edit == "report_exit_bool":
            m["report"]["reportExit"] = bool(status)
        elif edit == "space_in_label":
            other["proposed"] += " "
        elif edit == "report_mismatch":
            m["report"]["reportExit"] = 1-status
        else:
            raise AssertionError(edit)
        for obj, outcome in [(clean, "D"), (other, "H")]:
            value = scramble(obj, seed)
            cases.append(dict(id=hash_text(compact(value))[:10], pair=n+1, edit=edit, kind=kind,
                              expected=outcome, fixture=value))
    return cases


def schedule(cases):
    for offset in range(1000):
        ordered = sorted(cases, key=lambda x: hash_text(f"transfer-{offset}-{x['id']}"))
        blocks = [ordered[k:k+6] for k in range(0, len(ordered), 6)]
        if all(len({x["pair"] for x in group}) == 6 for group in blocks):
            return blocks
    raise RuntimeError("No disjoint block schedule")


def jobs(root):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    folder = Path(root) / "first-use/model-check"
    fixture = runpy.run_path(str(folder / "fixtures.py"))
    checklist = runpy.run_path(str(folder / "checklist/design.py"))["CHECKLIST"]
    dispatch = runpy.run_path(str(folder.parent / "dispatch.py"))
    past = fixture["create"]()
    cases = fresh()
    assert len(cases) == len({r["id"] for r in cases}) == 108
    assert {r["id"] for r in cases}.isdisjoint(r["id"] for r in past)
    assert Counter(r["edit"] for r in cases) == {e: 6 for e in EDITS}
    for r in cases:
        real = dispatch["decide"](**r["fixture"])
        assert real == (r["fixture"]["proposed"] if r["expected"] == "D" else "HOLD")
    plan = []
    orders = list(permutations("SPB"))
    for i, block in enumerate(schedule(cases)):
        for arm in orders[i % 6]:
            count = ARMS[arm]
            prefix = checklist.replace("6-character", f"{count}-character")
            for start in range(0, 6, count):
                part = block[start:start+count]
                text = prefix + "\n".join(compact(x["fixture"]) for x in part)
                system, model, limit = (fixture[k] for k in ("SYSTEM", "MODEL", "LIMIT"))
                s = hash_text(compact([system, text, model, limit]))
                plan.append(dict(index=len(plan), block=i+1, arm=arm, ids=[x["id"] for x in part],
                                 prompt=text, prompt_sha256=s, system=system, model=model, limit=limit,
                                 expected="".join(x["expected"] for x in part)))
    assert len(plan) == len({j["prompt_sha256"] for j in plan}) == 180
    for arm in ARMS:
        assert Counter(k for j in plan if j["arm"] == arm for k in j["ids"]) == Counter(r["id"] for r in cases)
    return plan


def signature(plan):
    return hash_text("".join(j["prompt_sha256"] for j in plan))


if __name__ == "__main__":
    plan = jobs(HERE.parents[2])
    print(len(plan), signature(plan))
