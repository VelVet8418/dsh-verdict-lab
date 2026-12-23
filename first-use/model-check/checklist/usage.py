"""Check the de-identified transport totals against the paired design. No requests."""
import csv
import json
from pathlib import Path
import runpy

D = Path(__file__).resolve().parent


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    jobs = runpy.run_path(str(D / "design.py"))["jobs"](D.parents[2])
    observations = json.loads((D / "observations.json").read_bytes())["calls"]
    with (D / "usage.csv").open(encoding="utf8", newline="") as stream:
        usage = list(csv.DictReader(stream, strict=True))
    assert len(jobs) == len(usage) == len(observations) == 32
    fields = ("prompt_tokens", "completion_tokens", "total_tokens", "elapsed_centis")
    rows = {"C": [], "K": []}
    for j, u, result in zip(jobs, usage, observations, strict=True):
        assert j["index"] == int(u["index"]) == result["index"]
        assert j["arm"] == u["arm"] and not result["failures"]
        assert j["prompt_sha256"] == result["prompt_sha256"]
        assert ("misses" in result) != ("invalid_chars" in result)
        assert set(u) == set(fields) | {"index", "arm"}
        row = tuple(int(u[k]) for k in fields)
        assert all(x > 0 for x in row) and row[0] + row[1] == row[2]
        rows[j["arm"]].append(row)
    assert [x["index"] for x in observations if "invalid_chars" in x] == [14]
    totals = {k: tuple(map(sum, zip(*arm, strict=True))) for k, arm in rows.items()}
    assert totals == {"C": (26664, 16343, 43007, 15499), "K": (15960, 7532, 23492, 7716)}
    assert len(rows["C"]) == len(rows["K"]) == 16
    for c, k in zip(rows["C"], rows["K"], strict=True):
        assert all(y < x for x, y in zip(c, k, strict=True))
    print(json.dumps({k: dict(zip(fields, row, strict=True)) for k, row in totals.items()}))


if __name__ == "__main__":
    main()
