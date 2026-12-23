"""Audit this published two-order snapshot. Standard library, read only, no model calls."""
import argparse
from collections import Counter, defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(folder):
    calls = json.loads((folder / "observations.json").read_bytes())["calls"]
    with (folder / "policy-items.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == len({r["id"] for r in rows}) == 96, "item coverage")
    require(len(calls) == 32 and all(c["index"] == i for i, c in enumerate(calls)), "schedule")
    blocks, pairs = defaultdict(list), defaultdict(list)
    for row in rows:
        b = int(row["block"])
        p = int(row["first_pos"])
        require(1 <= b <= 16 and int(row["reverse_pos"]) == 7 - p, "position mismatch")
        label = row["expected"]
        require(label in ("D", "H"), "label")
        for i, (side, pos) in enumerate((("first", p), ("reverse", 7 - p))):
            call = calls[2 * (b - 1) + i]
            if "misses" in call:
                miss = call["misses"]
                require(sorted(set(miss)) == miss and all(type(x) is int and 1 <= x <= 6 for x in miss)
                        and "invalid_chars" not in call, "miss positions")
                decoded = label if pos not in miss else {"H": "D", "D": "H"}[label]
            else:
                require("invalid_chars" in call, "snapshot has an unfinished block")
                decoded = "invalid"
            require(decoded == row["raw_" + side], "derived decision mismatch")
        blocks[b].append(row)
        pairs[row["pair"]].append(row)
    require(len(blocks) == 16 and all(sorted(int(r["first_pos"]) for r in group) == list(range(1, 7))
                                      for group in blocks.values()), "block coverage")
    require(len(pairs) == 48 and all(sorted(r["expected"] for r in group) == ["D", "H"]
                                     and len({r["block"] for r in group}) == 2
                                     for group in pairs.values()), "control and edit pairs")
    return calls, rows, blocks, pairs


def valid(r):
    return all(r[k] in ("D", "H") for k in ("raw_first", "raw_reverse"))


def hit(r):
    return r["raw_first"] == r["expected"], r["raw_reverse"] == r["expected"]


def scores(group):
    return tuple(sum(hit(r)[i] for r in group) for i in (0, 1))


def audit(folder):
    calls, rows, blocks, pairs = load(folder)
    shared = {b: group for b, group in blocks.items() if all(map(valid, group))}
    require(set(blocks) - set(shared) == {13}, "unexpected common sample")
    common = [r for r in rows if valid(r)]
    print("All scheduled hits", scores(rows), "of", len(rows))
    print("Common classes", dict(Counter(r["expected"] for r in common)))
    print("Common items (first correct, reverse correct)", dict(Counter(map(hit, common))))
    complete = [group for group in pairs.values() if all(map(valid, group))]
    print("Common control/edit pairs", len(complete),
          "both members correct", tuple(sum(scores(g)[i] == 2 for g in complete) for i in (0, 1)))
    print("All complete pairs by pass", tuple(sum(all(r[k] in ("D", "H") for r in g)
                                                   for g in pairs.values()) for k in ("raw_first", "raw_reverse")))
    print("All pairs with both hits", tuple(sum(scores(g)[i] == 2 for g in pairs.values()) for i in (0, 1)))

    def show(name, ids):
        group = [r for b in sorted(ids) for r in shared[b]]
        a, z = scores(group)
        print(name, sorted(ids), "items", len(group), "hits", a, z, "change", z - a)

    show("Matched", shared)
    # fixtures.schedule alternates AB and BA beginning with AB in block 1.
    show("A then B", [b for b in shared if b % 2])
    show("B then A", [b for b in shared if not b % 2])
    retried = {b for b in shared if calls[2 * b - 1]["failures"]}
    show("Reverse after failures", retried)
    show("Reverse without failures", shared.keys() - retried)
    show("First imperfect", [b for b, g in shared.items() if scores(g)[0] < 6])
    show("First exact", [b for b, g in shared.items() if scores(g)[0] == 6])

    changes = {b: z - a for b, g in sorted(shared.items()) for a, z in [scores(g)]}
    print("Block changes", changes)
    for k in (1, 2, 3):
        margins = {drop: sum(v for b, v in changes.items() if b not in drop)
                   for drop in combinations(changes, k)}
        print("Omit", k, "subsets", len(margins), "items left", 6 * (len(shared) - k),
              "margin range", min(margins.values()), max(margins.values()),
              "nonpositive", [d for d, v in margins.items() if v <= 0])
    show("Outside blocks 1, 3, 7", shared.keys() - {1, 3, 7})

    wrong = {r["id"] for r in common if hit(r) == (False, False)}
    print("Shared errors", [(r["block"], r["id"], r["edit"], r["expected"], r["raw_first"])
                            for r in common if r["id"] in wrong])
    flagged = {r["block"] for r in rows if not valid(r) or r["raw_first"] != r["raw_reverse"]}
    unresolved = {r["id"] for r in rows if not valid(r) or r["raw_first"] != r["raw_reverse"]}
    whole = {r["id"] for r in rows if r["block"] in flagged}
    proposed = {r["id"] for r in common if r["raw_first"] == r["raw_reverse"] == "D"}
    for label, queue in (("Unresolved", unresolved), ("Flagged blocks", whole),
                         ("Unresolved plus joint D in flagged blocks", unresolved | (proposed & whole)),
                         ("All joint D only", proposed)):
        print(label, len(queue), "shared errors included", len(queue & wrong))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path(__file__).resolve().parent)
    audit(parser.parse_args().folder)
