"""Validate one or more independent encoder journals. Python 3.10+, standard library."""
import json
import math
import sys
from pathlib import Path
from statistics import median

ORDERS = ("ASG", "SGA", "GAS", "GSA", "SAG", "AGS")
HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate JSON field")
    return data


def valid_number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def check(path):
    lines = path.read_text(encoding="utf8").splitlines()
    require(len(lines) == 37, "expected metadata and 36 child records")
    meta, *rows = [json.loads(line, object_pairs_hook=unique) for line in lines]
    platform = meta["platform"]
    require(platform in ("win32", "linux"), "platform")
    require(meta == dict(schema="dsh-burst-v1", node="v24.22.3", platform=platform,
                         arch="x64", pool=4, bytes=8192, warmup=5, measured=41,
                         timeoutMs=60000), "protocol mismatch")
    schedule = [(i, n, arm) for i, order in enumerate(ORDERS, 1)
                for n in ((1, 32) if i % 2 else (32, 1)) for arm in order]
    failures = 0
    for line, (row, expected) in enumerate(zip(rows, schedule, strict=True), 2):
        where = f"line {line}"
        require((row["block"], row["n"], row["arm"]) == expected, where + " schedule")
        require(type(row["block"]) is int and type(row["n"]) is int, where + " counters")
        fields = {"block", "n", "arm", "exit"}
        code = row["exit"]
        require(code is None or type(code) is int, where + " exit")
        if "failure" in row:
            reason = row["failure"]
            require(set(row) == fields | {"failure"}, where + " failed fields")
            require(reason in ("timeout", "spawn", "signal", "nonzero", "output"), where + " reason")
            require((code == 0) == (reason == "output"), where + " invalid failure")
            require(reason != "nonzero" or code is not None, where + " nonzero exit")
            require(reason != "signal" or code is None, where + " signal")
            failures += 1
            print(platform, expected, reason, code)
            continue
        require(set(row) == fields | {"result"} and code == 0, where + " success")
        result = row["result"]
        require(set(result) == {"decoded", "wall", "lag", "wallMs", "lagMs"}, where + " result")
        require(type(result["decoded"]) is int and result["decoded"] == 46 * row["n"], where + " frames")
        for metric in ("lag", "wall"):
            samples = result[metric]
            require(isinstance(samples, list) and len(samples) == 41 and all(map(valid_number, samples)),
                    where + " " + metric)
            stats = result[metric + "Ms"]
            require(stats == {"median": median(samples), "p95": sorted(samples)[38]}
                    and all(map(valid_number, stats.values())), where + " " + metric + " statistics")

    print(f"{platform} {36 - failures}/36 complete, times in milliseconds")
    print("width arm   lag median    lag p95   wall median   wall p95")
    for n in (1, 32):
        group = [row for row in rows if row["n"] == n]
        if any("failure" in r for r in group):
            print(n, "incomplete, no summary")
            continue
        for arm in "ASG":
            values = [r["result"] for r in group if r["arm"] == arm]
            stats = [median(v[key][stat] for v in values)
                     for key in ("lagMs", "wallMs") for stat in ("median", "p95")]
            print(f"{n:>5} {arm:>3}", " ".join(f"{x:>11.4f}" for x in stats))
    return failures


if __name__ == "__main__":
    files = list(map(Path, sys.argv[1:])) or [HERE / "win32.jsonl", HERE / "linux.jsonl"]
    raise SystemExit(int(bool(sum(check(file) for file in files))))
