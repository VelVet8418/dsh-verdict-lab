"""Check frozen benchmark evidence offline. No SDK, Node or upstream checkout required."""
import hashlib
import json
from pathlib import Path
import re
from statistics import median

BASE = Path(__file__).resolve().parent
# Bind the published observations to a specific protocol and runner. check_paired.py
# separately validates individual measurements, failures and derived statistics.
PINS = {
    "resolver/SHA256SUMS": "3973648025bc61d7ea1f1e3c4e30d276a0097adc23078b173901292c865f1f2c",
    "frames/report.json": "44eed36450ac35f8e2fead38bd60b5ffcfc6674cf02312cb6dd207a2d38b75a3",
    "replay/plan.md": "baf4dd55f39349f9b1fd0fe9167010bfba40f2ee9b17e37a5a3f60a3911c9af3",
    "replay/latency.mjs": "a827a1712dae7d15b01eab19a8efb577cc31220632be834870712dced33fa269",
    "replay/model.mjs": "2e077ad996cde6e0c1a627d7d6f13020bf78596c9eee8ca143fbf0338bfe2d7f",
    "replay/run.mjs": "e70ae122776cd3b13f125939e9c3854e520935806b0187f7281242f0268ff899",
    "replay/variants.mjs": "e0d305d49b5b7eff5736703df3d050877f78eff3b43f6a8463ac5b8e610d2f47",
    "replay/worker.mjs": "028309ad6be890f8117cb2819572caa18ea7d4c0f64503377a977c386c7a81d4",
    "data/paired.json": "ec413e8e8f8286f7341af72d7b28f401a6cf69d2a25ccfe80f05e4419bd973cf",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(name, digest):
    path = BASE / name
    require(path.resolve().is_relative_to(BASE), f"unexpected path: {name}")
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, f"SHA-256 mismatch: {name}")
    return data.decode("utf-8")


def resolver(manifest):
    rows = [line.split("  ") for line in manifest.splitlines()]
    files = {name: checked("resolver/" + name, digest) for digest, name in rows}
    require(len(files) == len(rows) == 10, "resolver manifest coverage")
    example = json.loads(files["example.json"])
    calls = example["calls"]
    baseline = calls["entries"] + calls["installation"] + 2
    require(calls["calls"] == dict(original=baseline, published=baseline,
                                   candidate=baseline - calls["installation"]), "resolver call count")
    stats = example["standaloneFunction"]
    pairs = [(p["original"], p["candidate"]) for p in stats["pairs"]]
    require(stats["n"] == 2 * len(pairs) == 12 and stats["variantsFaster"] == sum(a > b for a, b in pairs)
            and abs(stats["pairedSavingMs"] - median(a - b for a, b in pairs)) < 1e-9
            and abs(stats["pairedSavingPercent"] - median(100 * (a - b) / a for a, b in pairs)) < 1e-9,
            "resolver standalone pair statistics")
    for profile in example["launchDiagnostics"].values():
        require(profile["completePairs"] < 4 and profile["paired"] is None, "underpowered launch summary")
    return example


def frames(report, example):
    files = {name: checked("frames/" + name, digest) for name, digest in report["filesSha256"].items()}
    require(set(files) == {"check.mjs", "codec.mts", "small-frame.patch", "small-frame-test.patch"},
            "frame evidence coverage")
    require(report["commit"] == example["commit"] and report["tools"]["@deepseek-ai/dsh-session"] == example["npm"],
            "upstream revision or session version")
    for name, digest in report["filesSha256"].items():
        if name != "check.mjs":
            require(f"'{name}': '{digest}'" in files["check.mjs"], f"Node pin: {name}")
    limit = report["limitBytes"]
    for name in ("codec.mts", "small-frame.patch"):
        require(f"const SYNC_FRAME_MAX_BYTES = {limit}" in files[name], f"byte limit: {name}")

    # The last column of each test row is the expected UTF-8 byte length.
    rows = re.findall(r"^\+    \['([^']+)', .+, (\d+|1024 \* 1024)\],$", files["small-frame-test.patch"], re.M)
    sizes = {label: 1024**2 if size == "1024 * 1024" else int(size) for label, size in rows}
    require(len(rows) == len(sizes) == 9 and sizes.keys() == report["dispatch"].keys(), "dispatch coverage")
    for side, observation in report["observations"].items():
        passed = 0
        for label, size in sizes.items():
            expected = "passed" if side == "candidate" or size > limit else "failed"
            require(report["dispatch"][label][side] == expected, f"{side}: {label}")
            passed += expected == "passed"
        require(observation["newTests"] == dict(passed=passed, total=len(rows)), f"{side}: new tests")
        require(observation["strictNoEmitExit"] == 0 and report["strictOptions"]["strict"]
                and report["strictOptions"]["noEmit"], f"{side}: strict typecheck")
        for name, count in (("zstd.compat.spec.ts", 1), ("zstd.spec.ts", 50)):
            require(observation["previousTests"][name] == dict(passed=count, total=count), f"{side}: {name}")
    portable = report["portable"]
    require(limit == 8192 and portable == dict(node=example["node"], inputs=15, atMost8192Bytes=10,
            differentEncodings=10, orderedFrames=30, rejectedChecksums=30, detectedTornCuts=3,
            completeLinesInRecoveredPrefix=1, rejectedInvalidMagic=True), "portable frame observations")


def main():
    artifacts = {name: checked(name, digest) for name, digest in PINS.items()}
    example = resolver(artifacts["resolver/SHA256SUMS"])
    frames(json.loads(artifacts["frames/report.json"]), example)
    paired = json.loads(artifacts["data/paired.json"])
    for platform, small in (("win32", 1103), ("linux", 1203)):
        host = paired[platform]
        rows = [row for pilot in host["pilots"] for row in pilot] + host["trace"]
        counts = {row["report"]["frames"]["small"] for row in rows if row["status"] == "complete"}
        require(host["node"] == example["node"] and counts == {small}, f"{platform}: instrumented frames")
    print("Verified 10 resolver files, 4 frame files and 9 dispatch cases, replay protocol, scripts and paired data")


if __name__ == "__main__":
    main()
