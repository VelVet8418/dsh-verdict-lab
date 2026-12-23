"""Check the first-use exercise, simulated log and self-contained replay offline."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import re
import runpy
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KIT = runpy.run_path(str(ROOT / "kit/score.py"))
TOOL = runpy.run_path(str(ROOT / "blind/tool-bench/check.py"))
QUEUE = runpy.run_path(str(HERE / "dispatch.py"))
GATE = QUEUE["API"]
PINS = {
    "cases.json": "910fc6ecd96ef04c22b007a86950e47bc5d8ab5fb6df83a347f902ece466a8ac",
    "key.json": "27f27c897c5f3be519c7c5f4ca408615d9abfebcbc5c34fe0154eddcdc57dd4c",
    "first.json": "4706958658f0b3cc40c8ad7209a9843869f4cae6f515407b029ad3cde894eb1f",
    "run.json": "4e1da167860400ee7b057f84675c3bf5ef63d602a8434e920f040a28a6d85411",
    "log.json": "0ecd2ce4916bba2bef164fa7d02327713829cbfbb4df77d7e587e4a3ae1f94bc",
}
SCREENSHOTS = [
    "57b258c235da96ff9912a7b16f61751deb2356afa7953235e0d2d7c41f6c6626",
    "6c77ae1d3a085538c2bd72728c76a0728f0cae18e3f0d35c9694446a0b85e48a",
    "a30ddc4014d8352f6eeceec41733feac4a40c74fb45148c76487907c82aac0b7",
    "83aa4d554059995bd4378faea9918226244cf5627e871598fe66718d54cf64b2",
    "7defce0a30f8239d15fadd732a85a7736fdea0efaa62ff0a09ba98152ffe0809",
    "baf5cef7a1e03e988820371687c21ece931563caaca82610ca2b79e2ee107c33",
]


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(name):
    data = (HERE / name).read_bytes()
    check(sha256(data).hexdigest() == PINS[name], name)
    return TOOL["load"](data.decode("utf8"))


def read_replay():
    html = (HERE / "index.html").read_text(encoding="utf8")
    raw = re.findall(r'<script id="payload" type="application/json">(.*?)</script>', html, re.S)
    check(len(raw) == 1, "replay payload count")
    data = TOOL["load"](raw[0])
    for expected, step in zip(SCREENSHOTS, data["steps"], strict=True):
        prefix, image = step["img"].split(",", 1)
        check(prefix == "data:image/png;base64" and
              sha256(b64decode(image, validate=True)).hexdigest() == expected, "screenshot")
    with zipfile.ZipFile(BytesIO(b64decode(data["archive"], validate=True))) as z:
        check(sorted(z.namelist()) == ["LICENSE", "README.md", "blind/followup/guard.py",
                                      "try_ledger.py"] and z.testzip() is None, "example archive")
        for path in ("LICENSE", "blind/followup/guard.py"):
            check(z.read(path) == (ROOT / path).read_bytes(), path)
        check(z.read("try_ledger.py") == data["snippet"].encode(), "example script")
    return data["records"]


def check_log():
    log = read("log.json")
    oracle = TOOL["FIX"]["oracle"](log["source"])
    check(log["synthetic"] is True and oracle == log["oracle"] ==
          {"total": 4, "uniqueClients": 2, "topPath": "/sale"}, "log reference")
    for i, (result, misses) in enumerate(zip(log["rows"], [[], ["topPath"], ["sequence"]], strict=True)):
        actual, checks = TOOL["judge"](oracle, json.dumps(result["actual"]), i != 2, True)
        check(result == {"actual": actual, "checks": checks, "deliver": all(checks.values())},
              "log replay")
        check([k for k, v in checks.items() if not v] == misses, "log negative control")


def main():
    cases, key = read("cases.json"), read("key.json")
    first, run = read("first.json"), read("run.json")
    check(len(cases) == len(key) == 14 and
          {case["id"] for case in cases} == set(key) == set(first) == set(run), "case IDs")
    capture = KIT["load"](ROOT / "kit/records/rc4.json")
    references = KIT["audit"](capture)
    proposals = ["".join(flags) for flags in product("SVU", repeat=3)]
    proposals.extend(["FIX", "KILL", "INVALID", "MISSING", "HOLD"])
    different = []
    delivered = blocked = abstained = 0
    for case, display in zip(cases, read_replay(), strict=True):
        k, row, proposed = case["id"], case["row"], case["proposed"]
        expected = key[k]
        ref = references[expected["source"]]
        if ref["kind"] == "trip":
            label = "".join(ref["states"][f][0] for f in KIT["TRIP"][:3])
        else:
            label = {"no_such_claim": "MISSING", "invalid_input": "INVALID"}.get(
                ref["kind"], ref.get("verdict"))
        reason = GATE["veto"](row)
        guard = GATE["guard"](row, proposed)
        domain = "HOLD" if reason else label
        release = proposed if proposed == domain else "HOLD"
        check((domain, reason, guard, release) == tuple(expected[x] for x in
              ("domain", "reason", "guard", "release")), k + " answer key")
        check(first[k] == {"domain": domain, "release": release}, k + " first answer")
        check(run[k] == {"guard": guard, "release": release}, k + " recorded run")
        check(QUEUE["domain"](row) == domain, k + " derived label")
        for option in proposals:
            want = option if reason is None and option == label else "HOLD"
            check(QUEUE["decide"](row, option) == want, k + " " + option)
        check(display == dict(case, domain=domain, veto=reason, first=first[k],
                              actualGuard=guard, recordedGuard=run[k]["guard"], queue=release,
                              expected=release, report=row["report"]), k + " HTML")
        delivered += release != "HOLD"
        blocked += reason is not None
        abstained += proposed == "HOLD"
        if guard != release:
            different.append(k)
    check((delivered, blocked, abstained) == (6, 4, 1), "breakdown")
    check(different == ["L47", "L25", "L79"], "policy differences")
    check_log()
    print("First use: 14 synthetic receipts, 6 deliveries, 8 holds, 3 policy differences.")
    print("Checked 14 x 32 proposal combinations, 3 log cases, 6 screenshots and the offline example.")


if __name__ == "__main__":
    main()
