"""Verify a fresh Linux matrix run, or check the portable summary offline."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent
runner = runpy.run_path(str(HERE / "run.py"))
PACKAGE, FOCUS, MATRIX, RED_GREEN, require, digest = (
    runner[key] for key in ("PACKAGE", "FOCUS", "MATRIX", "RED_GREEN", "require", "digest")
)
SPECS = {"focus": FOCUS, "regression": [RED_GREEN], "matrix": [MATRIX]}
# Sorted Vitest full titles with multiplicity and one LF per title, captured before the Linux run.
TITLES = {
    FOCUS[0]: (233, "f34384c39434e3bbb4989e9b0bbadd5485322a78a9ac45d8ef8b298649d4c786"),
    FOCUS[1]: (12, "339220e8f84ac7b3bee40d07e910b6e90d92d38239e145fcaa5582e8323a704b"),
    FOCUS[2]: (2, "753d817e4c48912081bbc797531e20b8a0816a2232fb46f058a7ff983443075f"),
    MATRIX: (4800, "0e6d66091c930ade37c3fceeddc0ef8fc5ec505feae581d0d8e94258db5fc30d"),
    RED_GREEN: (1, "1b9b2206a0ee6eebed9a06b2d7c5c77f1877eeb6229f4533089d859b4c99d4a1"),
}
RESOLVER = {"before": "ccc4090d48c502ad7adaee20e7010d17de46e3c171808ca23b3dfd16fb1519e2",
            "after": "982e73c7ca43c86adf527f3192b50ad255e837c7787ee3b1e3cd18151ee7e1f4"}
FAMILIES = {"placement": 2016, "root": 768, "workspace-declaration": 768, "node-comparison": 360,
            "node-legacy": 216, "request-form": 192, "helper-declaration": 192, "malformed-declaration": 144,
            "node-comparison-files": 128, "node-comparison-explicit": 16}
LAYOUTS = {"pnpm-monorepo": 2196, "single-flat": 1428, "single-pnpm": 1176}
COUNTS = {"before": [[2, 1], [2, 1]], "after": [[1, 1], [1, 1]]}
SYMLINK = "runtime resolution excludes profile symlinks to files from linked roots"


def audit_matrix(names):
    labels = [re.match(r"linked resolution differential matrix '([MNL]\d{4})' '([a-z-]+)' '([a-z-]+)'", s)
              for s in names]
    require(all(labels), "matrix label")
    expected = {f"{prefix}{n:04d}" for prefix, count in [("M", 4080), ("N", 504), ("L", 216)]
                for n in range(1, count + 1)}
    require(len(names) == len(expected) and {m[1] for m in labels} == expected, "missing or duplicate matrix IDs")
    require(Counter(m[2] for m in labels) == FAMILIES and Counter(m[3] for m in labels) == LAYOUTS, "strata")


def audit_run(output, label):
    run = output / label
    src = run / "src"
    require((run / "node.txt").read_text().strip() == "v24.22.3", "Node version")
    require(digest(src / PACKAGE / "src/profile-resolution/resolver.ts") == RESOLVER[label], "resolver")
    require(digest(src / PACKAGE / "tests" / RED_GREEN) ==
            "d0cfbae92f754f227dfa9a334ce3ceaf544d11834f7ffb0a08bc1f5149b5c672", "regression source")
    steps = [json.loads(line) for line in (run / "steps.jsonl").read_bytes().splitlines()]
    require([(s["step"], s["exit"]) for s in steps] ==
            [("tsc", 0), ("focus", 0), ("regression", int(label == "before")), ("matrix", 0)], "step exits")
    out = dict(resolverSha256=digest(src / PACKAGE / "src/profile-resolution/resolver.ts"), tscExit=steps[0]["exit"])
    for group, files in SPECS.items():
        data = json.loads((run / (group + ".json")).read_bytes())
        expected_failures = int(label == "before" and group == "regression")
        count = sum(TITLES[name][0] for name in files)
        require(data["success"] is (not expected_failures), "Vitest outcome")
        require([data["num" + field + "Tests"] for field in ("Total", "Passed", "Failed", "Pending", "Todo")]
                == [count, count - expected_failures, expected_failures, 0, 0], "Vitest counts")
        require(sorted(Path(r["name"]) for r in data["testResults"]) ==
                sorted(src / PACKAGE / "tests" / name for name in files), "spec paths")
        if group != "regression":
            out[group + "Passed"] = data["numPassedTests"]
        for file in data["testResults"]:
            name = Path(file["name"]).name
            rows = file["assertionResults"]
            titles = sorted(row["fullName"] for row in rows)
            title_sum = sha256(("\n".join(titles) + "\n").encode()).hexdigest()
            require((len(rows), title_sum) == TITLES[name], "test titles in " + name)
            if name == MATRIX:
                audit_matrix(titles)
            if name == FOCUS[0]:
                require(titles.count(SYMLINK) == 1, "file symlink case")
                out["fileSymlink"] = next(r["status"] for r in rows if r["fullName"] == SYMLINK)
            if name == RED_GREEN:
                out["regression"] = rows[0]["status"]
                out["calls"] = COUNTS["after"]
            if expected_failures:
                test, = rows
                message, = test["failureMessages"]
                match = re.fullmatch(r"AssertionError: expected (.+) to deeply equal (.+)", message.splitlines()[0])
                require(test["status"] == "failed" and match and json.loads(match[1]) == COUNTS["before"]
                        and json.loads(match[2]) == COUNTS["after"], "unexpected regression failure")
                out["calls"] = json.loads(match[1])
            else:
                require(all(r["status"] == "passed" and not r["failureMessages"] for r in rows), "failed or skipped")
    return out


def summary():
    return dict(commit="9e7a0955611d0ce6ad198b8b750cbb90ee1d120b", platform="linux", arch="x64", node="v24.22.3",
                inputSha256=runner["SOURCE"], patches=runner["PATCHES"],
                specs={k: dict(count=n, titlesSha256=h) for k, (n, h) in TITLES.items()},
                families=FAMILIES, layouts=LAYOUTS,
                runs={label: dict(resolverSha256=RESOLVER[label], tscExit=0, matrixPassed=4800, focusPassed=247,
                                  fileSymlink="passed", regression="failed" if label == "before" else "passed",
                                  calls=COUNTS[label]) for label in RESOLVER})


def main(args):
    for name, expected in runner["PATCHES"].items():
        require(digest(HERE.parent / "resolver" / name) == expected, "patch identity")
    require(digest(HERE / "versions.json") == "6998a8b896fee134468fdd78905ffaf317fed069eae76d094510645cc5a07228",
            "version list")
    if len(args) == 1:
        result = summary()
        runs = {label: audit_run(Path(args[0]).resolve(), label) for label in RESOLVER}
        require(result["runs"] == runs, "unexpected before/after results")
        print(json.dumps(dict(result, runs=runs), indent=2))
    elif not args:
        published = json.loads((HERE / "results.json").read_bytes())
        require(json.dumps(published, sort_keys=True) == json.dumps(summary(), sort_keys=True), "published summary")
        print("Linux matrix summary and patch digests match. No Vitest run or local reports checked.")
    else:
        raise SystemExit("check.py [RUN_DIRECTORY]")


if __name__ == "__main__":
    main(sys.argv[1:])
