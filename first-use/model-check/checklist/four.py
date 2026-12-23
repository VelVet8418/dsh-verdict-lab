"""Recount the four published D/H decisions per item. Standard library, no network."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
ARMS = ("previous_first", "previous_reverse", "C", "K")
PIN = "00764fab48922b114a7f87cb681f0e519ac77d70aff5fc0b8e0d9b8a3ec6bd71"


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, strict=True))


def errors(rows, release):
    """Return false deliveries, false holds."""
    wrong = Counter(r["expected"] for r in rows if release(r) != (r["expected"] == "D"))
    return wrong["H"], wrong["D"]


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[2])
    parser.add_argument("--items", type=Path, default=HERE / "items.csv")
    args = parser.parse_args()
    assert sha256(args.items.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == PIN
    rows = table(args.items)
    earlier = table(args.root / "first-use/model-check/policy-items.csv")
    source = runpy.run_path(str(args.root / "first-use/model-check/fixtures.py"))
    fixtures = {r["id"]: r for r in source["create"]()}
    logic = runpy.run_path(str(args.root / "first-use/dispatch.py"))
    api = logic["API"]
    assert len(rows) == len(earlier) == len({r["id"] for r in rows}) == len(fixtures) == 96
    for r, past in zip(rows, earlier, strict=True):
        case = fixtures[r["id"]]
        assert all(r[k] == past[k] for k in ("block", "pair", "id", "edit", "expected"))
        assert all(r[k] == str(case[k]) for k in ("pair", "edit", "expected"))
        assert (r["position"], r["previous_first"], r["previous_reverse"]) == (
            past["first_pos"], past["raw_first"], past["raw_reverse"])
        assert all(r[k] in ("D", "H", "invalid") for k in ARMS)
        f = case["fixture"]
        r["veto"] = api["veto"](f["row"]) is None
        r["guard"] = api["guard"](**f) != "HOLD"
        r["dispatch"] = logic["decide"](**f) != "HOLD"
        assert r["dispatch"] == (r["expected"] == "D")
        r["votes"] = sum(r[k] == "D" for k in ARMS)

    shared = [r for r in rows if all(r[k] != "invalid" for k in ARMS)]
    assert {int(r["block"]) for r in rows if r not in shared} == {8, 13}
    assert Counter(r["expected"] for r in shared) == {"D": 43, "H": 41}
    assert Counter(Counter(r["pair"] for r in shared).values()) == {1: 12, 2: 36}
    # Each tuple is hits, valid, false deliveries, false holds.
    for k, own, common in zip(ARMS,
            [(70,90,12,8), (90,96,4,2), (68,90,15,7), (76,96,13,7)],
            [(64,84,12,8), (80,84,3,1), (62,84,15,7), (64,84,13,7)], strict=True):
        for sample, target in ((rows, own), (shared, common)):
            valid = [r for r in sample if r[k] != "invalid"]
            assert (sum(r[k] == r["expected"] for r in valid), len(valid),
                    *errors(valid, lambda r: r[k] == "D")) == target
        print(k, "own", own, "shared", common)

    votes = Counter((r["expected"], r["votes"]) for r in shared)
    for label, expected in [("H", [15,14,8,3,1]), ("D", [0,1,5,10,27])]:
        assert [votes[label,v] for v in range(5)] == expected
        print(label, "0 through 4 votes to deliver", expected)
    assert Counter(r["votes"] for r in shared if r["votes"] in (0,4)) == {0:15, 4:28}
    assert sum(0 < r["votes"] < 4 for r in shared) == 41
    repeat = Counter((r["previous_first"] == r["expected"], r["C"] == r["expected"]) for r in shared)
    assert repeat == {(True,True):53, (False,False):11, (False,True):9, (True,False):11}
    print("Repeated code prompt, earlier correct / C correct", dict(repeat))
    bad = [r for r in shared if all(r[k] != r["expected"] for k in ARMS)]
    assert [r["id"] for r in bad] == ["939faf3dd1"]
    tool = fixtures[bad[0]["id"]]["fixture"]
    assert tool["row"]["toolStatus"] == "failed" and api["veto"](tool["row"]) == "completion"
    assert bad[0]["votes"] == 4 and not bad[0]["guard"]
    print("Only unanimous error", bad[0]["id"], "failed tool, blocked by veto and guard")

    for n, bare, gated in zip(range(1,5), [(26,0), (12,1), (4,6), (1,16)],
                              [(2,0), (1,1), (0,6), (0,16)], strict=True):
        assert errors(shared, lambda r: r["votes"] >= n) == bare
        for key in ("veto", "guard"):
            assert errors(shared, lambda r: r["votes"] >= n and r[key]) == gated
        print("Minimum D votes", n, "false deliveries / false holds", bare, "with veto or guard", gated)
    for key, total, matched in [("veto",9,7), ("guard",3,2), ("dispatch",0,0)]:
        assert errors(rows, lambda r: r[key]) == (total,0)
        assert errors(shared, lambda r: r[key]) == (matched,0)
        print(key, "alone, false deliveries across 96 / 84", total, matched, "false holds 0")
    assert Counter(r["edit"] for r in shared if r["guard"] and r["expected"] == "H") == {
        "conflicting_label":2}


if __name__ == "__main__":
    main()
