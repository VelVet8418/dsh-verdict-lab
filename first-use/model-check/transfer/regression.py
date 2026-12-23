"""Mutate offline observations. No model calls or file writes."""
from copy import deepcopy
from pathlib import Path
import runpy


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    here = Path(__file__).resolve().parent
    batch = runpy.run_path(str(here.parent / "batch/analyze.py"))
    assert all((here.parent / "batch" / n).read_text("utf8") == text
               for n, text in batch["compute"]().items())
    suite = runpy.run_path(str(here / "analyze.py"))
    jobs, samples, rules = suite["checked_inputs"]()
    raw = rules["read"](here / "observations.json")
    def parse(doc):
        return suite["derive"](jobs, deepcopy(samples), doc)
    assert all((here / n).read_text("utf8") == text for n, text in parse(raw).items())
    bad = [
        ("index", False), ("prompt_sha256", "other"), ("failures", [200]),
        ("failures", [429] * 5), ("ms", 0), ("ms", True), ("ms", 11),
        ("misses", [True]), ("misses", [2]), ("misses", [1, 1]), ("misses", [0]),
        ("invalid_chars", 20), ("answer", "D"), ("usage", {}), ("usage", dict(
            prompt_tokens=8, completion_tokens=2, total_tokens=11)),
    ]
    for field, value in bad:
        obj = deepcopy(raw)
        obj["calls"][0][field] = value
        try:
            parse(obj)
        except (ValueError, AssertionError):
            continue
        raise ValueError(field)
    test = deepcopy(raw)
    for arm in "BPS":
        idx = next(i for i, r in enumerate(jobs) if r["arm"] == arm)
        item = test["calls"][idx]
        del item["misses"]
        item["invalid_chars"] = 2
    result = suite["json"].loads(parse(test)["summary.json"])
    assert len(result["invalid"]) == 3
    for a in "BPS":
        assert result["available"][a]["n"] == 108 - suite["N"][a]
        assert result["shared"][a]["n"] == 102
        assert result["hold_invalid"][a]["n"] == 108
    print(len(bad), "invalid records rejected. Three missing calls remove six shared items.")


if __name__ == "__main__":
    main()
