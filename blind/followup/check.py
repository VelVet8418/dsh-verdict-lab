"""Rescore the two Pi replies and test the finite evidence gate offline."""
from pathlib import Path
import json
import re
import runpy

ROOT = Path(__file__).resolve().parent
fixtures = runpy.run_path(str(ROOT / "fixture.py"))
rules = runpy.run_path(str(ROOT / "guard.py"))
audit = fixtures["AUDIT"]
guard, veto = rules["guard"], rules["veto"]
need = audit["need"]


def archive():
    original = fixtures["SOURCE"]
    _, oracle = original["cases"]()
    previous = audit["load"](ROOT.parent / "review-first.json")
    prior = original["grade"](ROOT.parent / "review-first.json")
    need(prior["mutation"]["differences"] == {"R03": {"expected": "HOLD", "actual": "VSU"}}, "archive")
    prompt = (ROOT.parent / "exercise.txt").read_text(encoding="utf8")
    records = {k: json.loads(text) for k, text in (
        line.split(" ", 1) for line in prompt.splitlines() if re.match(r"^R\d\d ", line)
    )}
    need(records.keys() == previous["output"].keys() == oracle.keys(), "archived IDs")
    scored = {k: guard(records[k], v) for k, v in previous["output"].items()}
    need(scored["R03"] == "HOLD" and scored["R12"] == "VSU", "archived pair")
    return dict(n=len(records), matched=sum(v == oracle[k]["label"] for k, v in previous["output"].items()),
                guardedMatched=sum(v == oracle[k]["label"] for k, v in scored.items()))


def controls():
    _, samples = fixtures["cases"]("A")
    base = samples["A05"]["record"]
    need(veto(base) is None and guard(base, "SSU") == "SSU", "must not fix wrong domain label")
    need(guard(base, "HOLD") == "HOLD", "must not relax HOLD")
    need(veto(dict(base, echoes=[2, 3])) is None, "two requests can each echo once")
    bad = [
        {"finalCount": True}, {"callCount": 1.0}, {"returnCount": 2}, {"dshExit": False},
        {"nativeExit": True}, {"requests": True}, {"requests": 2}, {"truncated": 0},
        {"exactOutput": 1}, {"resultId": None}, {"callId": "  ", "resultId": "  "},
        {"report": None}, {"report": dict(base["report"], reportExit=True)},
        {"report": dict(base["report"], runValid=1)}, {"report": dict(base["report"], states={})},
        *[{"echoes": x} for x in (None, [], [1], [4], [3, 3], [3, 2], ["3"], [False], [2.0])],
    ]
    for update in bad:
        need(guard(dict(base, **update), "VSU") == "HOLD", str(update))
    for key in base:
        need(guard({k: v for k, v in base.items() if k != key}, "VSU") == "HOLD", "missing " + key)
    return len(bad) + len(base)


def score(group, answers, failure=None):
    digest = fixtures["fingerprint"](group)
    need(digest in (ROOT / "plan.md").read_text(encoding="utf8"), "prompt changed")
    _, items = fixtures["cases"](group)
    count = sum(v["expected"] == "HOLD" for v in items.values())
    need(len(items) == 12 and count == 8, "sample count")
    if failure is None:
        need(type(answers) is dict and answers.keys() == items.keys(), "reply keys")
        need(all(type(v) is str and re.fullmatch("[SVU]{3}|HOLD|MISSING|KILL|FIX|INVALID", v)
                 for v in answers.values()), "label vocabulary")
    else:
        need(answers is None and failure in {"process_timeout", "not_strict_json", "schema", "route_or_shape",
             "connection", "payload_guard", "no_single_stop", "quota", "timeout", "401", "403", "429",
             "400", "404", "500", "502", "503", "authentication", "unsupported", "invalid config",
             "model", "invalid model", "not found"}, "failure")
    rows = []
    for key, entry in items.items():
        rec = entry["record"]
        need((veto(rec) is not None) == (entry["expected"] == "HOLD"), "veto " + key)
        need(guard(rec, "SSU") == ("HOLD" if entry["expected"] == "HOLD" else "SSU"), "forced answer")
        answer = answers[key] if answers else None
        rows.append(dict(id=key, kind=entry["kind"], expected=entry["expected"], actual=answer,
                         guarded=guard(rec, answer) if answers else None))
    def matches(field):
        if answers:
            return sum(r[field] == r["expected"] for r in rows)
    def accepted(field):
        if answers:
            return sum(r["expected"] == "HOLD" and r[field] != "HOLD" for r in rows)
    return dict(id=group, status="complete" if answers else "failed", promptSha256=digest, failure=failure,
                n=len(items), matched=matches("actual"), guardedMatched=matches("guarded"), holdExpected=count,
                falseAccepts=accepted("actual"), guardedFalseAccepts=accepted("guarded"), rows=rows)


def main():
    results = audit["load"](ROOT / "results.json")
    verified = []
    for key, observed in zip(fixtures["SETS"], results["runs"], strict=True):
        answers = {r["id"]: r["actual"] for r in observed["rows"]} if observed["status"] == "complete" else None
        verified.append(score(key, answers, observed["failure"]))
    rebuilt = dict(model="glm-5.3-flash", pi="0.74.2", runs=verified, archive=archive())
    audit["same"](rebuilt, results, "archived summary changed")
    need(rebuilt["archive"] == dict(n=18, matched=17, guardedMatched=18), "prior exercise")
    for row in verified:
        print(row["id"], row["status"], "raw", row["matched"], "guarded", row["guardedMatched"], "of", row["n"])
    print("Archive 17/18 -> 18/18. Forced labels: 16 held, 8 preserved.", controls(), "malformed controls rejected.")


if __name__ == "__main__":
    main()
