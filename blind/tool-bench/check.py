"""Verify the archived, restricted Pi deliveries offline with the Python standard library."""
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent
FIX = runpy.run_path(str(ROOT / "fixtures.py"))
LOGS, digest = FIX["LOGS"], FIX["digest"]
TOOLS = ["read_access_log", "write_report_json"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(text):
    def unique(fields):
        require(len(dict(fields)) == len(fields), "duplicate key")
        return dict(fields)
    return json.loads(text, object_pairs_hook=unique,
                      parse_constant=lambda _: require(False, "non-finite number"))


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))


def judge(expected, text, sequence, unchanged):
    """A correct total never compensates for a missing tool call or a malformed object."""
    try:
        actual = load(text) if type(text) is str and len(text.encode()) <= 4096 else None
    except ValueError:
        actual = None
    obj = actual if type(actual) is dict else {}
    strict = (obj.keys() == expected.keys() and type(obj["total"]) is int and type(obj["uniqueClients"]) is int
              and (obj["topPath"] is None or type(obj["topPath"]) is str))
    fields = {k: k in obj and canonical(obj[k]) == canonical(v) for k, v in expected.items()}
    checks = dict(sequence=sequence, unchanged=unchanged, strict=strict, **fields)
    return actual, checks


def summarize(key, receipt):
    source = LOGS[key]
    expected = FIX["oracle"](source)
    require(tuple(expected.values()) == FIX["EXPECTED"][key], "disagreeing oracles")
    require(digest(source) in (ROOT / "tools.mjs").read_text(encoding="utf8"), "input pin")
    require(receipt["promptSha256"] == digest(FIX["PROMPT"]), "prompt pin")
    require(receipt["inputSha256"] == digest(source), "wrong fixture")
    require(receipt["reportSha256"] == digest(receipt["reportText"]), "report digest")
    turns, paired, tools = receipt["turns"], receipt["paired"], receipt["tools"]
    sequence = (paired is True and tools == TOOLS and type(turns) is int and turns == 3
                and receipt["stop"] == "stop" and canonical(receipt["cliExit"]) == "0")
    unchanged = receipt["observedSha256"] == digest(source)
    actual, checks = judge(expected, receipt["reportText"], sequence, unchanged)
    return dict(id=key, status="pass" if all(checks.values()) else "mismatch",
                expected=expected, actual=actual, checks=checks, failure=None, **receipt)


def negative_controls():
    expected = FIX["oracle"](LOGS["tie"])
    text = canonical(expected)
    extra = canonical(dict(expected, extra=0))
    double = text[:-1] + ',"total":5}'
    for changed in (extra, double):
        _, checks = judge(expected, changed, True, True)
        require(not checks["strict"], "extra or duplicate field accepted")
    mutations = [
        (text, False, True), (text, True, False), (extra, True, True), (double, True, True),
        ('{"total":', True, True), ('null', True, True), (text.replace("5", "NaN"), True, True),
        (canonical(dict(expected, total=5.0)), True, True),
        (canonical(dict(expected, uniqueClients=2)), True, True),
        (canonical(dict(expected, topPath="/item2")), True, True),
    ]
    for changed, sequence, unchanged in mutations:
        require(not all(judge(expected, changed, sequence, unchanged)[1].values()), "mutation passed")
    empty = FIX["oracle"](LOGS["empty"])
    for wrong in (dict(empty, total=False), dict(empty, topPath=""), dict(empty, uniqueClients=False),
                  dict(total=0, uniqueClients=0)):
        require(not all(judge(empty, canonical(wrong), True, True)[1].values()), "empty mutation passed")
    return len(mutations) + 4


def main():
    doc = load((ROOT / "results.json").read_text(encoding="utf8"))
    fields = ("tools", "turns", "paired", "stop", "cliExit", "promptSha256", "inputSha256",
              "observedSha256", "reportSha256", "reportText")
    rows = []
    for key, observed in zip(LOGS, doc["runs"], strict=True):
        rows.append(summarize(key, {k: observed[k] for k in fields}))
    passed = sum(r["status"] == "pass" for r in rows)
    rebuilt = dict(model="glm-5.3-flash", pi="0.74.2", n=len(LOGS), passed=passed, runs=rows)
    require(canonical(rebuilt) == canonical(doc), "summary mismatch")
    require(passed == 4, "archived delivery failed")
    print(f"Pi file exercises: {passed}/{len(rows)}. Rejected {negative_controls()} negative controls.")


if __name__ == "__main__":
    main()
