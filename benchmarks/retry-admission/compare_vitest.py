"""Compare two local Vitest 4 JSON reports with the published format regression.
Prints counts and a digest only. Original JSON reports can include private paths.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON key")
        return result

    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def compare(report, reference):
    total = reference["total"]
    expected = {"numTotalTests": total, "numPassedTests": total, "numFailedTests": 0,
                "numPendingTests": 0, "numTodoTests": 0, "numFailedTestSuites": 0,
                "numPendingTestSuites": 0}
    require(report["success"] is True and all(type(report[k]) is int and report[k] == v
            for k, v in expected.items()), "unexpected report counts or unsuccessful run")
    require(report["numTotalTestSuites"] == report["numPassedTestSuites"] > 0, "suite counts")
    files = {}
    names = []
    for suite in report["testResults"]:
        name = suite["name"].replace("\\", "/").rsplit("/", 1)[-1]
        require(name not in files and suite["status"] == "passed", "duplicate or failed file")
        files[name] = len(suite["assertionResults"])
        for test in suite["assertionResults"]:
            require(test["status"] == "passed" and not test["failureMessages"], "failed or skipped test")
            # Retain repeated titles. Several parameterized tests have the same display name.
            names.append((name, test["fullName"], test["status"]))
    require(files == reference["perFile"] and len(names) == total, "test coverage changed")
    digest = sha256(json.dumps(sorted(names)).encode()).hexdigest()
    require(digest == reference["testsSha256"], "test identity changed")
    return len(files), len(names), digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    refs = read(Path(__file__).with_name("regression.json"))["rounds"][-1]["arms"]
    results = []
    for side, path in (("A", args.original), ("B", args.candidate)):
        try:
            results.append(compare(read(path), refs[side]))
        except (OSError, KeyError, ValueError, TypeError, AttributeError, IndexError) as error:
            raise SystemExit(f"{side} does not match the published report ({type(error).__name__}).") from None
    require(results[0] == results[1], "different checks across runs")
    files, tests, digest = results[0]
    print(f"A and B match the archive. {tests} passes across {files} files each. SHA-256 {digest}")


if __name__ == "__main__":
    main()
