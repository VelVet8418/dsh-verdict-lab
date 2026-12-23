"""Assemble the bilingual, standalone benchmark notebook without a network or bundler."""
from pathlib import Path
import argparse
import json

ROOT = Path(__file__).resolve().parent
UI = ROOT / "ui"


def read(path):
    return (ROOT / path).read_text(encoding="utf8")


def data():
    files = {
        "host": "data/host.json", "diagnostics": "data/diagnostics.json", "paired": "data/paired.json",
        "retry": "retry-pairs/results.json", "admission": "retry-admission/results.json",
        "attempts": "retry-admission/earlier-pilot.json", "formatTests": "retry-admission/regression.json", "matrix": "matrix/results.json", "frames": "frames/report.json",
        "community": "../research/community-bmk.json", "model": "../blind/followup/results.json",
        "tools": "../blind/tool-bench/results.json", "boot": "boot/results.json",
        "logFirst": "../blind/log-first.json", "filesFirst": "../blind/files-first.json",
        "logChecks": "../blind/checks.json",
        "linuxHost": "linux/host.json", "linuxOpen": "linux/session-open.json",
    }
    records = {key: json.loads(read(path)) for key, path in files.items()}
    records["admissionLoop"] = json.loads(read("retry-admission/pilot.txt").splitlines()[-1])
    opened = json.loads(read("../research/session-open.json"))
    records["opened"] = {"runs": [{k: v for k, v in row.items() if k not in ("started", "finished")}
                                   for row in opened["runs"]]}
    records["burst"] = {p: [json.loads(row) for row in read("burst/" + p + ".jsonl").splitlines()]
                        for p in ("win32", "linux")}
    return records


def build(records):
    payload = json.dumps(records, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    source = read(UI / "template.html")
    notices = "\n\n".join(read(name).strip() for name in ("../LICENSE", "../blind/LICENSE-Bit0620.txt"))
    if "-->" in notices:
        raise ValueError("invalid license comment")
    source = source.replace("<!doctype html>", "<!doctype html>\n<!--\n" + notices + "\n-->")
    for marker, files in [
        ("styles", ["base.css", "score.css", "paired.css", "boot.css", "trace.css", "verdict.css", "peer.css"]),
        ("scripts", ["trace.js", "verdict.js", "peer.js", "main.js", "score.js", "paired.js", "boot.js", "history.js", "start.js"]),
    ]:
        contents = "\n".join(read(UI / name) for name in files)
        if "</script" in contents.lower() or "</style" in contents.lower():
            raise ValueError("unexpected closing tag")
        source = source.replace("{{" + marker + "}}", contents)
    if source.count("{{data}}") != 1:
        raise ValueError("missing data slot")
    return source.replace("{{data}}", payload.replace("<", r"\u003c")).encode("utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if index.html differs")
    args = parser.parse_args()
    result = build(data())
    page = ROOT / "index.html"
    if args.check:
        if result != page.read_bytes():
            raise ValueError("rebuild benchmarks/index.html with benchmarks/build.py")
        print("Offline benchmark page matches all sources and data,", len(result), "bytes")
    else:
        page.write_bytes(result)
        print("Built", page.name, len(result), "bytes")


if __name__ == "__main__":
    main()
