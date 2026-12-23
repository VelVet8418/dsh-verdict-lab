"""Small offline fixtures for receipt.py. No DSH installation required."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

api = runpy.run_path(str(Path(__file__).with_name("receipt.py")))
receipt, main = api["receipt"], api["main"]
FIRST, AGENT = api["FIRST"], api["AGENT"]
EXCESS, PROFILE = api["EXCESS"], api["PROFILE"]
MARK = "PRIVATE-MARKER"


def worker(name, report, **extra):
    return dict(worker=name + ".worker.js", report=report, exitCode=0, timedOut=False, signal=None, **extra)


class Capture(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.entry = dict(suite=FIRST, attempt=1, workers=5, signal=None, exitCode=0, results=[])
        self.meta = dict(commit=api["PIN"], releaseVersion=api["RELEASE"], runs=[self.entry],
                         runtime=dict(node="v24.22.3", platform="win32", arch="x64", cpu=MARK), path=MARK)
        self.log = dict(workers=[], payloads=[], stderr=MARK)
        self.first()

    def first(self, middle=250):
        tag = FIRST + "/" + EXCESS
        values = [10, middle + 20, middle + 19, middle + 40, middle + 25]
        self.log["workers"] = [worker(FIRST, dict(promptToRequestMs=[t, 20, 90, 2]), log=MARK) for t in values]
        self.log["payloads"] = [dict(benchmark=tag, budgetMs=250, conversations=4,
                                     samples=[dict(firstMs=t, laterMs=20, excessMs=t-20) for t in values],
                                     medianMs=dict(first=middle+20, later=20, excess=middle))]
        self.entry["results"] = [dict(benchmark=tag, metric="excessMs", kind="time", ms=middle,
                                      budgetMs=250, affects=MARK)]
        self.entry["exitCode"] = int(middle > 250)

    def save(self):
        (self.root / "results.json").write_text(json.dumps(self.meta), encoding="utf-8")
        if self.log is not None:
            path = self.root / (self.entry["suite"] + "-1.json")
            path.write_text(json.dumps(self.log), encoding="utf-8")

    def run_one(self, key=EXCESS):
        self.save()
        result = receipt(self.root)
        self.assertNotIn(MARK, json.dumps(result))
        return result["runs"][0]["metrics"][key]

    def test_linux_host_samples_skip_unrelated_session_logs(self):
        # Reconstruct the two timing suites from the public, reduced Linux archive.
        host_path = Path(__file__).resolve().parents[1] / "linux" / "host.json"
        host = json.loads(host_path.read_text(encoding="utf-8"))
        self.meta["runtime"].update(platform=host["platform"], arch=host["arch"], node=host["node"])
        self.meta["runs"] = []
        self.log = None
        for run in host["runs"]:
            suite = run["suite"]
            workers, scores, payloads = [], [], []
            if suite == AGENT:
                workers.extend(worker(name, {"seeded": True}, mode="seed") for name in (AGENT, "child-catalog"))
            for key in api["BUDGETS"][suite]:
                m = run["metrics"][key]
                tag = suite + "/" + key
                budget = m["budgetMs"]
                if suite == FIRST:
                    workers.extend(worker(FIRST, dict(promptToRequestMs=ts)) for ts in m["rawMs"])
                    middle = {k[:-2]: api["median"](r[k] for r in m["pairs"]) for k in m["pairs"][0]}
                    data = dict(conversations=4, samples=m["pairs"], medianMs=middle)
                else:
                    workers.extend(worker(api["WORKERS"][key], report, mode=key) for report in m["stages"])
                    values = m["samplesMs"]
                    data = dict(workload=api["WORKLOAD"], samples=m["stages"],
                                totalMs=dict(min=min(values), median=m["medianMs"], max=max(values)))
                payloads.append(dict(benchmark=tag, budgetMs=budget, **data))
                scores.append(dict(benchmark=tag, budgetMs=budget, kind="time", ms=m["medianMs"],
                                   metric="excessMs" if suite == FIRST else "totalMs"))
            self.meta["runs"].append(dict(suite=suite, attempt=1, workers=run["workers"],
                                          signal=None, exitCode=run["exit"], results=scores))
            (self.root / (suite + "-1.json")).write_text(json.dumps(dict(workers=workers, payloads=payloads)),
                                                         encoding="utf-8")
        for attempt in (1, 2):
            self.meta["runs"].append(dict(suite="session-open", attempt=attempt, workers=42,
                                          signal=None, exitCode=1, results=[MARK]))
            (self.root / f"session-open-{attempt}.json").write_text(MARK, encoding="utf-8")
        self.save()
        result = receipt(self.root)
        self.assertEqual((result["platform"], result["arch"], result["schema"]), ("linux", "x64", "dsh-peer-v1"))
        self.assertNotIn(MARK, json.dumps(result))
        self.assertEqual([r["suite"] for r in result["runs"]], [FIRST, AGENT])
        for row, archived in zip(result["runs"], host["runs"], strict=True):
            for key, m in archived["metrics"].items():
                for field in ("samplesMs", "medianMs", "status", "budgetMs"):
                    self.assertEqual(row["metrics"][key][field], m[field])

    def test_platform_boundaries(self):
        for platform, arch in [("linux", "arm64"), ("linux", "ia32"), ("darwin", "x64")]:
            self.meta["runtime"].update(platform=platform, arch=arch)
            with self.subTest(platform=platform, arch=arch), self.assertRaises(ValueError):
                self.run_one()
        session = dict(suite="session-open", attempt=1, exitCode=1, signal=None)
        self.meta["runs"].append(session)
        self.meta["runtime"].update(platform="win32", arch="x64")
        with self.assertRaises(ValueError):
            self.run_one()
        self.meta["runtime"]["platform"] = "linux"
        self.first(300)
        self.assertEqual(self.run_one()["status"], "OVER")
        for runs in [[session], [self.entry, session, dict(self.entry, attempt=2)],
                     [self.entry, session, session], [self.entry, dict(session, suite=MARK)]]:
            self.meta["runs"] = runs
            with self.subTest(runs=runs), self.assertRaises(ValueError):
                self.run_one()

    def test_threshold_and_signed_difference(self):
        metric = self.run_one()
        self.assertEqual(metric["samplesMs"], [-10, 250, 249, 270, 255])
        self.assertEqual((metric["medianMs"], metric["status"]), (250, "OK"))
        self.first(250.005)
        self.assertEqual(self.run_one()["status"], "OVER")

    def test_retry_without_detail_does_not_copy_the_score(self):
        self.first(300)
        self.meta["runs"].append(dict(self.entry, attempt=2))
        self.save()
        a, b = receipt(self.root)["runs"]
        self.assertEqual(a["metrics"][EXCESS]["status"], "OVER")
        self.assertEqual(b["detail"], "absent")
        missing = b["metrics"][EXCESS]
        self.assertEqual((missing["unknown"], missing["unattempted"]), ([1, 2, 3, 4, 5], []))
        self.assertIsNone(missing["medianMs"])

    def test_failed_sample_and_unattempted(self):
        self.entry.update(workers=3, exitCode=1, results=[])
        self.log["workers"] = self.log["workers"][:2] + [
            dict(worker="first-request.worker.js", exitCode=1, timedOut=False, signal=None, stderr=MARK)]
        self.log["payloads"] = []
        metric = self.run_one()
        self.assertEqual(metric, dict(budgetMs=250, samplesMs=[-10, 250], medianMs=None,
                                     failedSample=3, unattempted=[4, 5], unknown=[], status="MISSING"))
        self.entry["results"] = [dict(benchmark=FIRST + "/" + EXCESS, ms=120)]
        with self.assertRaises(ValueError):
            self.run_one()

    def test_termination_without_score(self):
        self.entry.update(exitCode=None, signal="SIGTERM", results=[])
        metric = self.run_one()
        self.assertEqual((len(metric["samplesMs"]), metric["medianMs"], metric["status"]), (5, None, "MISSING"))

    def test_failed_setup_never_consumes_a_measurement_slot(self):
        self.entry.update(suite=AGENT, workers=1, exitCode=1, results=[])
        seed = dict(worker=AGENT + ".worker.js", mode="seed", exitCode=None, signal="SIGKILL", timedOut=True)
        self.log.update(workers=[seed], payloads=[])
        self.save()
        run = receipt(self.root)["runs"][0]
        self.assertEqual(run["workers"], 1)
        for m in run["metrics"].values():
            self.assertEqual((m["failedSample"], m["unattempted"], m["status"]), (None, [1, 2, 3, 4, 5], "MISSING"))

    def test_timeout_at_outer_worker_has_no_inferred_cause(self):
        self.entry.update(workers=1, exitCode=1, results=[])
        worker = dict(worker=FIRST + ".worker.js", exitCode=None, signal="SIGKILL", timedOut=True)
        self.log.update(workers=[worker], payloads=[])
        metric = self.run_one()
        self.assertEqual((metric["failedSample"], metric["samplesMs"]), (1, []))
        self.assertNotIn("cause", metric)

    def test_profile_workload_and_timing(self):
        tag = AGENT + "/" + PROFILE
        score = dict(kind="time", benchmark=tag, metric="totalMs", budgetMs=7000, ms=7300)
        self.entry.update(suite=AGENT, workers=7, exitCode=1, results=[score])
        report = dict(bootMs=1000, turnsMs=6200, closeMs=100, totalMs=7300, requests=200, toolCalls=800)
        self.log["workers"] = [worker(name, {"seeded": True}, mode="seed") for name in (AGENT, "child-catalog")]
        self.log["workers"].extend(worker(PROFILE, dict(report, path=MARK), mode=PROFILE) for _ in range(5))
        self.log["payloads"] = [dict(benchmark=tag, budgetMs=7000, workload=api["WORKLOAD"],
                                     totalMs=dict(min=7300, median=7300, max=7300), samples=[report] * 5)]
        metric = self.run_one(PROFILE)
        self.assertEqual((metric["status"], metric["medianMs"]), ("OVER", 7300))
        self.assertEqual(self.run_one("catalog")["unattempted"], [1, 2, 3, 4, 5])
        for change in [dict(toolCalls=799), dict(requests=199), dict(closeMs=0), dict(closeMs=-1)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.log["workers"][-1]["report"] = dict(report, **change)
                self.run_one(PROFILE)

    def test_invalid_metadata_or_samples(self):
        for obj, key, value in [
            (self.meta, "commit", MARK), (self.meta["runtime"], "node", "v24.1.2\n" + MARK),
            (self.entry, "attempt", 2), (self.entry, "workers", 6), (self.entry, "suite", MARK),
            (self.entry["results"][0], "budgetMs", 251), (self.entry["results"][0], "ms", 250.01),
            (self.log["workers"][0], "worker", MARK), (self.log["workers"][0], "exitCode", 1),
            (self.log["payloads"][0], "samples", []), (self.log["workers"][0], "report", 0),
            *[(self.log["workers"][0]["report"], "promptToRequestMs", [x, 20, 90, 2])
              for x in (False, None, MARK, -1, float("nan"), float("inf"))],
        ]:
            with self.subTest(field=key, value=value):
                original = obj[key]
                obj[key] = value
                try:
                    with self.assertRaises((ValueError, TypeError)):
                        self.run_one()
                finally:
                    obj[key] = original

    def test_cli_output_and_errors_do_not_echo_inputs(self):
        output = self.root / (MARK + ".json")
        self.save()
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            args = [str(self.root), "-o", str(output)]
            self.assertEqual(main(args), 0)
            content = output.read_text(encoding="utf-8")
            self.assertEqual(json.loads(content), receipt(self.root))
            self.assertEqual(main(args), 2)
            self.assertEqual(output.read_text(encoding="utf-8"), content)
            self.assertEqual(main([str(self.root / MARK)]), 2)
            for text in ['{"runs": [], "runs":[]}', '{"unexpected":', "null"]:
                (self.root / "results.json").write_text(text, encoding="utf-8")
                self.assertEqual(main([str(self.root)]), 2)
        self.assertNotIn(MARK, content + out.getvalue() + err.getvalue())
        self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
