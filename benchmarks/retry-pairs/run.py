"""Focused A/B replay in a disposable Linux working directory. No downloads or installed-package writes."""
from hashlib import sha256
import json
from pathlib import Path
import os
import re
from statistics import median
import subprocess
import sys

HERE = Path(__file__).resolve().parent
HASHES = {
    "A": "9e643199d522a4fb729fe512fe60216c49cc9066ac7829590ddf27d2264e4817",
    "B": "650b0bad1b60b881d4bbf24a2f230603a2ec4880ae70233af143f8a7be67b7f1",
}
PLAN = "193648832d494107e0efe1017955adedba144be52bbcff66713b77a52c35c9e4"
ENTRY = Path("runtime/node_modules/@deepseek-ai/dsh-session-format-v3-to-v4/lib/index.js")
TAG = "session-open/retry-heavy-reopen/first-history"
WORK = dict(events=30123, retryEvents=20000, frames=20041, logicalBytes=6750599, compressedBytes=4137662)
ORDER = ["AB", "AB", "BA", "AB", "BA", "AB", "BA"]


def require(value, why):
    if not value:
        raise ValueError(why)


def pinned(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, path.name)
    return raw.decode("utf8")


def write(path, content):
    with Path(path).open("xb") as out:
        out.write(content.encode())


def apply(source, patch):
    lines = source.split("\n")
    pos = 0
    result = []
    for chunk in patch.split("\n@@ -")[1:]:
        head, *rows = chunk.splitlines()
        start = int(head.split(",")[0]) - 1
        require(pos <= start < len(lines), "hunk start")
        result.extend(lines[pos:start])
        pos = start
        for row in rows:
            require(row[0] in " +-", "hunk marker")
            if row[0] != "+":
                require(lines[pos] == row[1:], "hunk context")
                pos += 1
            if row[0] != "-":
                result.append(row[1:])
    result.extend(lines[pos:])
    return "\n".join(result)


def prepare(patch_path):
    pinned(HERE / "plan.md", PLAN)
    original = pinned(ENTRY, HASHES["A"])
    patch = pinned(patch_path, "4a1ade0e924091189baa09212d482b44918d5e65dab05b05784c5fea088ccfac")
    candidate = apply(original, patch)
    require(sha256(candidate.encode()).hexdigest() == HASHES["B"], "candidate")
    write("candidate.js", candidate)
    source = pinned(Path("run-host.mjs"), "1c2e5a936315ff31cf6a3b7fbfbd3d4e2c1ab6db5f7312ecf6b44b8fda48cdc4")
    # Hash snapshot records only after timing and both worker GC measurements.
    worker = """
  const worker = join(bench, 'session-open/session-open.worker.ts')
  replaceOne(worker, 'report = await host.measure()', 'report = await host.measure()\\n  report.receipt = globalThis.pairReceipt(host.retained.first.value.records)')
  const testFile = join(bench, 'session-open/session-open.bench.ts')
  replaceOne(testFile, '    const { events, retryEvents, frames, logicalBytes, compressedBytes } = facts',
    "    const { events, retryEvents, frames, logicalBytes, compressedBytes } = facts\\n    const inputSha256 = (await import('node:crypto')).createHash('sha256').update(await readFile(facts.path)).digest('hex')")
  replaceOne(testFile, "benchmark: 'session-open/retry-heavy-reopen/first-history',",
    "benchmark: 'session-open/retry-heavy-reopen/first-history', inputSha256,")
"""
    changes = [
        ("  const { build }", worker + "  const { build }"),
        ("'--no-file-parallelism',", "'--no-file-parallelism', '-t', 'opening a retry-heavy Session in a new process',"),
        ("  process.env = env", """  process.env = { ...env, PAIR_SIDE: process.env.PAIR_SIDE,
    PAIR_ENTRY: join(runtime, '@deepseek-ai/dsh-session-format-v3-to-v4/lib/index.js') }"""),
        ("  const launcher = join(bench, 'support/built-worker.ts')",
         """  const launcher = join(bench, 'support/built-worker.ts')
  replaceOne(launcher, "      options.worker,", "      '--import'," + JSON.stringify(pathToFileURL(join(home, 'hook.mjs')).href) + ", options.worker,")"""),
    ]
    for old, new in changes:
        require(source.count(old) == 1, "runner change")
        source = source.replace(old, new)
    start = source.index("    if (initial.exitCode === 0)")
    end = source.index("  }\n  console.log('Result directory'", start)
    source = source[:start] + "    process.exitCode = initial.exitCode\n" + source[end:]
    write("pair.mjs", source)
    if HERE != Path.cwd():
        write("hook.mjs", (HERE / "hook.mjs").read_text(encoding="utf8"))
    return ["node", "pair.mjs", "upstream", "runtime/node_modules"]


def observe(directory, side, status, error):
    version = json.loads((directory / "results.json").read_bytes())
    runtime = version["runtime"]
    require([runtime[k] for k in ("node", "platform", "arch", "availableParallelism")]
            == ["v24.22.3", "linux", "x64", 2], "runtime")
    run, = version["runs"]
    item = json.loads((directory / "session-open-1.json").read_bytes())
    workers = item["workers"]
    require(len(workers) == run["workers"] == 5 and run["signal"] is None, "worker count")
    reports = []
    for w in workers:
        require(w["mode"] == "first-history" and w["exitCode"] == 0 and not w["timedOut"]
                and w["signal"] is None and "heapLimitMb" not in w, "worker exit")
        r = w["report"]
        require(r["events"] == 30123 and r["receipt"]["hits"] == 1
                and r["receipt"]["entrySha256"] == HASHES[side], "worker receipt")
        reports.append(r)
    content, = {r["receipt"]["recordsSha256"] for r in reports}
    payload, = item["payloads"]
    score, = run["results"]
    require(all(payload[k] == val for k, val in WORK.items()) and payload["sourceGeneration"] == "current-v4",
            "fixture workload")
    raw = [r["totalMs"] for r in reports]
    values = payload["result"]["totalMs"]["samples"]
    require(len(values) == 5 and all(abs(x-y) <= .0500001 for x, y in zip(raw, values, strict=True)), "samples")
    value = median(values)
    require(score["benchmark"] == payload["benchmark"] == TAG and score["metric"] == "totalMs"
            and score["budgetMs"] == payload["budgetMs"] == 250
            and score["ms"] == payload["result"]["totalMs"]["median"] == value, "timing")
    require(status == run["exitCode"] == int(value > 250), "suite exit")
    if status:
        require(re.search(r"AssertionError: expected [\d.]+ to be less than or equal to 250\b", error),
                "budget assertion")
    return dict(side=side, started=run["started"], finished=run["finished"], exit=status,
                workerExits=[w["exitCode"] for w in workers], hookHits=[r["receipt"]["hits"] for r in reports],
                inputSha256=payload["inputSha256"], recordsSha256=content, entrySha256=HASHES[side],
                rawMs=raw, samplesMs=values, medianMs=value)


def main(patch):
    command = prepare(patch)
    subprocess.run([*command, "--check"], check=True)
    output = dict(commit="9e7a0955611d0ce6ad198b8b750cbb90ee1d120b", version="0.3.0-rc.4",
                  node="v24.22.3", platform="linux", arch="x64", availableParallelism=2,
                  planSha256=PLAN, budgetMs=250, workload=WORK, runs=[])
    identity = None
    for index, order in enumerate(ORDER):
        for side in order:
            name = str(index) + side
            print("Starting", name, flush=True)
            with open(name + ".out", "xb") as stdout, open(name + ".err", "xb") as stderr:
                proc = subprocess.run([*command, "session-open"], env=dict(os.environ, PAIR_SIDE=side),
                                      stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
            try:
                logs = Path(name + ".out").read_text(encoding="utf8")
                directory, = re.findall(r"^Result directory (run-[a-zA-Z0-9_-]+)$", logs, re.M)
                result = observe(Path(directory), side, proc.returncode, Path(name + ".err").read_text(encoding="utf8"))
                current = result["inputSha256"], result["recordsSha256"]
                if identity is None:
                    identity = current
                require(current == identity, "different input or snapshot")
            except (ValueError, KeyError, IndexError, TypeError, OSError) as exc:
                print(name, "incomplete", type(exc).__name__, str(exc)[:120], flush=True)
                result = dict(side=side, exit=proc.returncode, medianMs=None)
            row = dict(pair=index, pilot=index == 0, **result)
            output["runs"].append(row)
            write(name + ".json", json.dumps(row, indent=2) + "\n")
            print(name, result["medianMs"], flush=True)
        if index == 0:
            require(all(r["medianMs"] is not None for r in output["runs"]), "pilot failure")
    write("results.json", json.dumps(output, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 2:
        raise SystemExit("run.py PATH_TO_RUNTIME_PATCH")
    main(Path(sys.argv[1]))
