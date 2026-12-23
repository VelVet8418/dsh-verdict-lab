"""Offline sensitivity analysis of incomplete four-vote rows. See MISSING.md."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
# Each entry is (false deliveries, false holds), at thresholds 1..4.
EXPECTED = {
    "shared": ([(26, 0), (12, 1), (4, 6), (1, 16)], [(2, 0), (1, 1), (0, 6), (0, 16)]),
    "hold": ([(26, 5), (12, 6), (4, 11), (1, 21)], [(2, 5), (1, 6), (0, 11), (0, 21)]),
    "count": ([(27, 0), (12, 1), (4, 7), (1, 21)], [(2, 0), (1, 1), (0, 7), (0, 21)]),
    "max": ([(33, 0), (13, 1), (4, 6), (1, 17)], [(3, 0), (1, 1), (0, 6), (0, 17)]),
}


def load(root):
    folder = root / "first-use/model-check"
    four = runpy.run_path(str(folder / "checklist/four.py"))
    path = folder / "checklist/items.csv"
    assert sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == four["PIN"]
    rows = four["table"](path)
    fixtures = {f["id"]: f for f in runpy.run_path(str(folder / "fixtures.py"))["create"]()}
    dispatch = runpy.run_path(str(root / "first-use/dispatch.py"))
    assert len(rows) == len(fixtures) == 96 and {r["id"] for r in rows} == set(fixtures)
    for r in rows:
        case = fixtures[r["id"]]
        f = case["fixture"]
        assert case["expected"] == r["expected"] in ("D", "H")
        assert (dispatch["decide"](**f) != "HOLD") == (r["expected"] == "D")
        r["guard"] = dispatch["API"]["guard"](**f) != "HOLD"
        votes = [r[k] for k in four["ARMS"]]
        assert set(votes) <= {"D", "H", "invalid"}
        r["missing"] = votes.count("invalid")
        r["votes"] = votes.count("D")
    return rows


def score(r, policy):
    if policy == "hold" and r["missing"]:
        return 0
    return r["votes"] + (r["missing"] if policy == "max" else 0)


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[2])
    rows = load(parser.parse_args().root.resolve())
    shared = [r for r in rows if not r["missing"]]
    partial = [r for r in rows if r["missing"]]
    assert Counter(r["expected"] for r in shared) == {"H": 41, "D": 43}
    assert Counter((r["block"], r["missing"]) for r in partial) == {("8", 1): 6, ("13", 1): 6}
    assert all(r["C" if r["block"] == "8" else "previous_first"] == "invalid" for r in partial)
    assert Counter((r["expected"], r["votes"]) for r in partial) == {
        ("H", 0): 6, ("H", 1): 1, ("D", 2): 1, ("D", 3): 4}
    assert [r["id"] for r in partial if r["guard"] and r["expected"] == "H"] == ["f6440f46a1"]
    print("Incomplete rows: block, id, expected, observed D votes, guard accepts")
    for r in partial:
        print(r["block"], r["id"], r["expected"], r["votes"], r["guard"])
    print("Policy, rows, gate, false deliveries / false holds for thresholds 1..4")
    for policy, expected in EXPECTED.items():
        sample = shared if policy == "shared" else rows
        for gated, target in enumerate(expected):
            result = []
            for n in range(1, 5):
                wrong = Counter(r["expected"] for r in sample
                                if ((score(r, policy) >= n and (not gated or r["guard"]))
                                    != (r["expected"] == "D")))
                result.append((wrong["H"], wrong["D"]))
            assert result == target, (policy, gated, result)
            print(policy, len(sample), "guard" if gated else "alone", *result)


if __name__ == "__main__":
    main()
