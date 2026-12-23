"""Validate and export paired, path-free SDK diagnostics using Python 3.10+."""
from argparse import ArgumentParser
from copy import deepcopy
from json import loads, dumps
from math import isfinite
from pathlib import Path
from statistics import median

BASE = Path(__file__).resolve().parent
NODE = "v24.22.3"
FORMAT = "dsh-frame-v1"
PLATFORMS = ("win32", "linux")
SIDES = ("before", "after")
STAGES = ["encode", "open", "stat", "write", "sync", "close"]
RESOLVER = "c8a0d24301b1419137d81fe60677355f2b6476d4feed2fc591f171c6712a8283"
STORAGE = {"before": "062bedf05da1c2963f1549e2dcdff875cee774e92aeef1493078df1309a3ff05",
           "after": "a058bce256a9491bf5fc6dfc8a69e1e44c114d28a1599ab13785e6d59dc1b0c8"}
TRACED = {"before": "a85cfa305a652e05a8f36c6b43757c4f76e8b653aa21880b8d1b20957bf60c8b",
          "after": "7c049d250859861604226f6bed9e05dedeecd8f74c85828a2ecb51684bd95000"}
BODY = "1ae76901bdd77c89c729b0332476f14817f1df2ca6de3aea7d9292e73724af29"
RECORDS = {"tool/call": 800, "tool/result": 800, "assistant/message": 200, "turn/end": 100}
EXIT = {"complete": 0, "failed": 1, "profile_timeout": 1, "init_timeout": 1, "request_timeout": 1,
        "worker_timeout": None, "spawn_failed": None, "unattempted": None}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate field")
    return obj


def read(path):
    return loads(Path(path).read_text(encoding="utf8"), object_pairs_hook=unique,
                 parse_constant=lambda _: require(False, "invalid number"))


def num(v):
    require(type(v) in (int, float) and 0 <= v < 1e9 and isfinite(v), "invalid measurement")
    return v


def series(v, n):
    require(type(v) is list and len(v) == n, "wrong sample count")
    return [num(x) for x in v]


def plan(n):
    return [{"pair": i, "variant": v} for i in range(1, n + 1) for v in (SIDES if i % 2 else SIDES[::-1])]


def report(raw, trace):
    require(raw["requests"] == 200 and raw["toolCalls"] == 800 and raw["records"] == RECORDS,
            "incorrect workload")
    require(raw["outputHash"] == BODY and raw["lines"] == 2706, "unexpected decoded session")
    require(type(raw["storedBytes"]) is int and 0 < raw["storedBytes"] < 100_000_000, "invalid size")
    r = {k: num(raw[k]) for k in ("totalMs", "bootMs", "turnsMs", "closeMs")}
    r["turnMs"] = series(raw["turnMs"], 100)
    require(min(r["turnMs"]) > 0 and abs(sum(r["turnMs"]) - r["turnsMs"]) < 0.0001, "turn sum")
    require(abs(r["totalMs"] - r["bootMs"] - r["turnsMs"] - r["closeMs"]) < 0.0001, "total sum")
    r.update(requests=200, toolCalls=800, records=RECORDS.copy(), lines=2706, outputHash=BODY,
             storedBytes=raw["storedBytes"])
    require(("frames" in raw) == trace, "instrumentation mismatch")
    if trace:
        f = raw["frames"]
        require((f["count"], f["appends"], f["tools"]) == (1203, 1201, 800), "append count")
        require(type(f["small"]) is int and 0 <= f["small"] <= 1203, "frame size count")
        stages, tools = (series(f[k], 6) for k in ("stagesMs", "toolStagesMs"))
        require(all(a <= b + .0001 for a, b in zip(tools, stages)), "subset duration")
        r["frames"] = dict(count=1203, appends=1201, tools=800, small=f["small"],
                           stagesMs=stages, toolStagesMs=tools)
    return r


def job(row, item, trace):
    require(row["pair"] == item["pair"] and row["variant"] == item["variant"], "incorrect order")
    status, side = row["status"], item["variant"]
    require(status in EXIT and type(row["exit"]) is type(EXIT[status]) and row["exit"] == EXIT[status],
            "status or exit")
    require(("report" in row) == (status == "complete"), "invalid completion")
    r = dict(item, status=status, exit=EXIT[status])
    if status != "unattempted":
        expected = {"resolver": RESOLVER, "storage": STORAGE[side], "loaded": (TRACED if trace else STORAGE)[side]}
        require(row["pins"] == expected, "unexpected experiment bytes")
        r["pins"] = expected
    if status == "complete":
        r["report"] = report(row["report"], trace)
    return r


def runs(rows, mode):
    expected = plan({"pilot": 1, "compare": 8, "trace": 4}[mode])
    require(type(rows) is list and len(rows) == len(expected), "incorrect number of slots")
    result = []
    stopped = False
    for row, item in zip(rows, expected):
        record = job(row, item, mode != "compare")
        require(stopped == (record["status"] == "unattempted"), "invalid stop boundary")
        stopped |= record["status"] in ("worker_timeout", "spawn_failed") or (
            mode == "pilot" and record["status"] == "failed")
        result.append(record)
    return result


def capture(raw, platform, mode):
    require(raw["mode"] == mode and raw["platform"] == platform and raw["node"] == NODE
            and raw["arch"] == "x64" and raw["trace"] is (mode != "compare"), "runtime mismatch")
    expected = plan({"pilot": 1, "compare": 8, "trace": 4}[mode])
    require(raw["plan"] == expected and 0 < len(raw["runs"]) <= len(expected), "invalid plan")
    require(all(r["status"] != "unattempted" for r in raw["runs"]), "unexpected private slot")
    rows = raw["runs"] + [dict(i, status="unattempted", exit=None) for i in expected[len(raw["runs"]):]]
    return runs(rows, mode)


def latency(rows):
    result = []
    order = [(pair, count, side) for pair in range(1, 7)
             for count in ((1, 32) if pair % 2 else (32, 1))
             for side in (SIDES if pair % 2 else SIDES[::-1])]
    require(type(rows) is list and len(rows) == len(order), "latency process count")
    for raw, (pair, count, side) in zip(rows, order):
        require((raw["pair"], raw["count"], raw["variant"], raw["rounds"]) == (pair, count, side, 41),
                "latency order")
        wall, lag = (series(raw[k], 41) for k in ("wall", "immediateLag"))
        stats = dict(medianWall=median(wall), medianLag=median(lag), p95Lag=sorted(lag)[38])
        require(all(num(raw[k]) == v for k, v in stats.items()), "median or nearest-rank p95")
        result.append(dict(pair=pair, count=count, variant=side, rounds=41, wall=wall, immediateLag=lag, **stats))
    return result


def summary(rows):
    both = [{x["variant"]: x["report"] for x in rows[i:i+2]} for i in range(0, len(rows), 2)
            if all(x["status"] == "complete" for x in rows[i:i+2])]
    out = dict(complete=len(both))
    if len(both) >= 6:
        for metric in ("turnsMs", "totalMs", "storedBytes"):
            pairs = [(x["before"][metric], x["after"][metric]) for x in both]
            delta = [a-b for a, b in pairs]
            out[metric] = dict(lower=sum(t > 0 for t in delta), saved=median(delta),
                               reductionPct=median(100*(a-b)/a for a, b in pairs))
        for side in SIDES:
            order = [rows[i:i+2] for i in range(0, len(rows), 2) if rows[i]["variant"] == side]
            matched = [{r["variant"]: r["report"]["turnsMs"] for r in row} for row in order
                       if all(r["status"] == "complete" for r in row)]
            out[side+"First"] = dict(complete=len(matched), faster=sum(x["after"] < x["before"] for x in matched))
    return out


def normalized(platform, pilots, comparison, traces, lags):
    require(platform in PLATFORMS and pilots and all(x["status"] == "complete" for x in pilots[-1]),
            "missing successful pilot")
    return dict(platform=platform, node=NODE, arch="x64", format=FORMAT, stages=STAGES.copy(),
                pilots=pilots, compare=comparison, trace=traces, latency=lags, summary=summary(comparison))


def export(pilots, compare, trace, lag):
    platform = compare["platform"]
    require(lag["platform"] == platform and lag["node"] == NODE, "latency environment")
    return normalized(platform, [capture(p, platform, "pilot") for p in pilots], capture(compare, platform, "compare"),
                      capture(trace, platform, "trace"), latency(lag["rows"]))


def verify(d):
    fresh = normalized(d["platform"], [runs(p, "pilot") for p in d["pilots"]], runs(d["compare"], "compare"),
                       runs(d["trace"], "trace"), latency(d["latency"]))
    require(dumps(fresh, sort_keys=True, allow_nan=False) == dumps(d, sort_keys=True, allow_nan=False),
            "unexpected fields or changed summary")
    return fresh


def check_archive():
    data = read(BASE / "data/paired.json")
    require(set(data) == set(PLATFORMS), "separate hosts required")
    for platform in PLATFORMS:
        d = verify(data[platform])
        windows = platform == "win32"
        require(d["platform"] == platform and len(d["pilots"]) == (3 if windows else 2), "pilot count")
        pairs = d["summary"]
        require(pairs["complete"] == (6 if windows else 8) and pairs["turnsMs"]["lower"] == (5 if windows else 8)
                and round(pairs["turnsMs"]["reductionPct"], 2) == (12.15 if windows else 4.83), "paired result")
        statuses = [r["status"] for r in d["trace"]]
        require(statuses == (["init_timeout"]*5 + ["worker_timeout"] + ["unattempted"]*2 if windows
                             else ["complete"]*8), "trace completion")
        missing = [(r["pair"], r["variant"], r["status"]) for r in d["compare"] if r["status"] != "complete"]
        require(missing == ([(5, "before", "profile_timeout"), (8, "before", "init_timeout")] if windows else []),
                "failed slots")
        print(platform, pairs["complete"], "pairs", round(pairs["turnsMs"]["reductionPct"], 3), "%")
    changes = [
        ("node", "v25"), ("platform", "other"), ("private", "extra"),
        ("compare", 0, "pair", 2), ("compare", 0, "pins", "storage", "changed"),
        ("compare", 0, "report", "turnMs", 0, 0), ("compare", 0, "report", "totalMs", 0),
        ("compare", 0, "report", "toolCalls", 799), ("compare", 0, "report", "outputHash", "other"),
        ("trace", 0, "report", "frames", "tools", 801),
        ("trace", 0, "report", "frames", "toolStagesMs", 1, 999999),
        ("latency", 2, "medianLag", 1), ("latency", 3, "p95Lag", 0), ("latency", 4, "wall", 3, -1),
        ("summary", "complete", 7), ("pilots", 1, 0, "status", "failed"),
    ]
    for *path, key, value in changes:
        broken = deepcopy(data["linux"])
        node = broken
        for k in path:
            node = node[k]
        node[key] = value
        try:
            verify(broken)
        except ValueError:
            continue
        raise ValueError("missed invalid input")
    require(summary(data["linux"]["compare"][:10]) == {"complete": 5}, "threshold")
    print(len(changes), "invalid inputs rejected, underpowered summary withheld")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--pilot", action="append", help="pilot results.json in execution order, repeat as needed")
    cli.add_argument("--compare", help="comparison results.json")
    cli.add_argument("--trace", help="instrumented results.json")
    cli.add_argument("--lag", help="latency output")
    cli.add_argument("--out", type=Path, help="new output file")
    cli.add_argument("--check", type=Path, help="check a single exported receipt")
    args = cli.parse_args()
    values = [args.pilot, args.compare, args.trace, args.lag, args.out]
    if args.check and not any(values):
        print(verify(read(args.check))["summary"])
    elif args.check or (any(values) and not all(values)):
        cli.error("use --check alone or supply all five export arguments")
    elif not any(values):
        check_archive()
    else:
        d = export(list(map(read, args.pilot)), read(args.compare), read(args.trace), read(args.lag))
        verify(d)
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            f.write(dumps(d, separators=(",", ":"), allow_nan=False) + "\n")
        print(d["summary"])


if __name__ == "__main__":
    main()
