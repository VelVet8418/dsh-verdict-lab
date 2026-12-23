"""Optional local browser checks. Requires Playwright and preinstalled browsers."""
import argparse
from pathlib import Path
import json
import tempfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent


def check(value, context):
    if not value:
        raise ValueError(context)


def example(linux=False):
    archive = json.loads((ROOT / ("linux/host.json" if linux else "data/host.json")).read_text(encoding="utf8"))
    run = archive["runs"][0]
    metric = run["metrics"]["first-conversation"]
    return {key: archive[key] for key in ["commit", "releaseVersion", "node", "arch", "platform"]} | {
        "schema": "dsh-peer-v1", "runs": [{
            "suite": "first-request", "attempt": 1, "exit": 0, "workers": 5, "detail": "present",
            "metrics": {"first-conversation": {
                "budgetMs": 250, "status": "OK", "samplesMs": metric["samplesMs"], "medianMs": metric["medianMs"],
                "failedSample": None, "unattempted": [], "unknown": [],
            }},
        }],
    }


def run(engine, url, options):
    with engine.launch(headless=True) as browser:
        for width in options.width:
            page = browser.new_page(viewport=dict(width=width, height=960), device_scale_factor=1,
                                    offline=engine.name != "webkit", reduced_motion="reduce")
            page.set_default_timeout(9000)
            issues = []
            page.on("pageerror", lambda err: issues.append(str(err)))
            page.on("console", lambda msg: issues.append(msg.text) if msg.type == "error" else None)
            page.on("request", lambda r: issues.append("network") if r.url.startswith(("http:", "https:")) else None)
            # WebKit on Windows rejects file: navigation in offline mode.
            for scheme in ["https", "http"]:
                page.route(scheme + "://**/*", lambda route: route.abort())
            page.goto(url)
            loc = page.locator

            def switch(tab):
                loc('[data-page="' + tab + '"]').press("Enter")
                loc('main[data-view="' + tab + '"]').wait_for()
                check(loc("#pages [aria-current]").count() == 1, "primary navigation")
                if tab == "pairs":
                    check(loc('.lab-topics a[aria-current][href="#pairs"]').count() == 1, "experiment navigation")
                layout()

            def choose(group, key):
                pick = '#' + group + ' [data-pick="' + str(key) + '"]'
                loc(pick).press("Enter")
                check(loc(pick).get_attribute("aria-pressed") == "true", pick)
                layout()

            def layout():
                check(not issues, issues)
                check(page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),
                      (engine.name, width, page.url, "overflow"))
                text = loc("main").inner_text()
                check(not any(t in text for t in ["undefined", "[object Object]", "NaN"]), "invalid text")

            def capture(name):
                if options.capture and engine.name == "chromium":
                    options.capture.mkdir(exist_ok=True, parents=True)
                    page.evaluate("window.scrollTo(0,0)")
                    page.screenshot(path=options.capture / f"{name}-{language}-{width}.png")

            def expand():
                page.evaluate("document.querySelectorAll('details').forEach(el=>el.open=true)")
                layout()
                page.evaluate("document.querySelectorAll('details').forEach(el=>el.open=false)")

            for language in ("zh", "en"):
                if language == "en":
                    loc("#language").press("Enter")
                    check(page.locator("html").get_attribute("lang") == "en", "language")
                switch("score")
                check(loc(".chart-grid.absent").count() == 5 and loc(".interrupted").count() == 2, "missing runs")
                check(loc(".opened-time").count() == 11 and "187.56" in loc("main").inner_text(), "budgets")
                check(loc(".pr-axis .mark").evaluate_all(
                    "xs=>xs.every(x=>!x.offsetWidth || x.offsetHeight < 18)"), "line-broken tick")
                capture("timings")
                loc(".process-row").last.press("Enter")
                check("B3" in loc("#process-text").inner_text(), "stage readout")
                for day, completed in (("20", 10), ("21", 8), ("22", 5)):
                    choose("dates", "2026-12-" + day)
                    check(loc(".process-row").count() == completed, "date")
                    expand()
                choose("host", "linux")
                check("2.93" in loc(".title").inner_text() and "302.4" in loc("#reopen").inner_text(), "Linux")
                check(loc(".opened-time .warn.measure").count() == 2, "retry endpoints")
                expand()
                choose("host", "win32")
                switch("boot")
                check("24.36" in loc(".title").inner_text() and loc("[data-boot-pair]").count() == 8, "sdk")
                check(loc(".boot-axis").count() == 8 and loc(".boot-pilot").count() == 1, "eight pairs")
                capture("boot")
                expand()
                choose("boot-profile", "sdk-minimal")
                check("12.09" in loc(".title").inner_text() and "5.175" in loc(".lab-note").first.inner_text(),
                      "minimal launch & AB order")
                choose("boot-platform", "win32")
                check("0/6" in loc(".title").inner_text() and loc(".boot-miss").count() == 8
                      and loc(".boot-axis").count() == 0 and not loc(".boot-pilot").count(), "no startup pairs")
                capture("boot-win")
                choose("boot-profile", "sdk")
                check("3/6" in loc(".title").inner_text() and loc(".boot-miss").count() == 4
                      and loc(".boot-axis").count() == 3, "partial startup")
                expand()
                choose("boot-platform", "linux")
                switch("pairs")
                check(loc("[data-pair]").count() == 8 and "12.15%" in loc(".title").inner_text(), "pairs")
                capture("pairs")
                for pair in ("5", "8", "2"):
                    loc('[data-pair="' + pair + '"]').press("Enter")
                    check(loc("#pair-focus details tbody tr").count() == 100, "turn breakdown")
                    layout()
                choose("pair-field", "totalMs")
                check("7.57%" in loc(".title").inner_text(), "full time")
                choose("pair-field", "storedBytes")
                check("0.092%" in loc(".title").inner_text(), "disk")
                choose("pair-field", "turnsMs")
                choose("pair-host", "linux")
                check("4.83%" in loc(".title").inner_text(), "compression pairs")
                choose("burst-width", "1")
                choose("burst-width", "32")
                expand()
                choose("pair-host", "win32")
                loc('.lab-topics [href="#history"]').press("Enter")
                loc("#history-plot").wait_for()
                check(loc('.lab-topics a[aria-current][href="#history"]').count() == 1
                      and loc('#pages a[aria-current][href="#pairs"]').count() == 1, "history navigation")
                check(loc("[data-history-pair]").count() == 10 and loc(".diff-track").count() == 6, "two experiments")
                check("10.15" in loc(".pair-caption").inner_text() and "100/100" in loc(".pair-caption").inner_text()
                      and "3.43%" in loc(".pair-caption").inner_text(), "paired medians")
                check(loc(".history-samples tbody tr").count() == 22 and
                      "24.3" in loc('[data-history-pair="9"].warn').inner_text(), "reversal and pilots")
                check("407/407" in loc("#format-checks").inner_text() and
                      "2,377" in loc("#format-checks").inner_text(), "format regression archive")
                capture("history")
                expand()
                loc('.lab-topics [href="#pairs"]').press("Enter")
                loc("#pair-host").wait_for()
                switch("trace")
                check(loc(".trace-grid [data-turn]").count() == 500, "heat map")
                capture("trace")
                loc(".trace-metric").select_option("7")
                loc(".trace-slowest").press("Enter")
                check("363.55" in loc(".trace-detail").inner_text(), "largest gap")
                loc('.trace-grid [aria-selected="true"]').press("End")
                page.keyboard.press("ArrowDown")
                check(loc('.trace-grid [aria-selected="true"]').get_attribute("data-run") == "2"
                      and loc(".trace-turn").input_value() == "100", "heatmap keys")
                expand()
                switch("verdict")
                check(loc(".verdict-task option").count() == 15, "exercises")
                handoff = loc(".verdict-handoff")
                check("dispatch.py L47" in handoff.inner_text() and
                      handoff.locator("a").get_attribute("href") ==
                      "https://github.com/VelVet8418/dsh-verdict-lab/tree/main/first-use", "queue example")
                for unit, cells, score in [("checks", 124, "61/62"), ("tasks", 30, "14/15")]:
                    loc(".verdict-unit[data-unit=" + unit + "]").press("Enter")
                    check(loc(".verdict-slab span").count() == cells and score in loc("main").inner_text(), unit)
                expand()
                check(loc(".verdict-tools tbody tr").count() == 24, "tool results")
                check("JSON" in loc("#first-log").inner_text() and "5/6" in loc("#first-log").inner_text()
                      and loc("#first-log tbody tr").count() == 4, "first log failure and extra key")
                capture("grading")
                switch("peer")
                loc("#peer-linux").press("Enter")
                check(loc("#peer-day").is_disabled() and loc(".peer-row").count() == 5
                      and "48.59" in loc(".peer-baseline").first.inner_text(), "Linux reference")
                linux_data = json.dumps(example(linux=True)).encode()
                loc("#peer-file").set_input_files(dict(name="linux.json", mimeType="application/json", buffer=linux_data))
                loc(".peer-other .peer-number").first.wait_for()
                check("48.59" in loc(".peer-other").first.inner_text(), "Linux import")
                capture("peer")
                loc("#peer-clear").press("Enter")
                loc("#peer-example").press("Enter")
                current = loc(".peer-row").first
                if current.get_attribute("open") is not None:
                    current.locator("summary").press("Enter")
                current.locator("summary").press("Enter")
                loc(".peer-row[open]").first.wait_for()
                loc("#peer-clear").press("Enter")
                payload = example()
                data = json.dumps(payload).encode()
                file = dict(name="local.json", mimeType="application/json", buffer=data)
                loc("#peer-file").set_input_files(file)
                loc("#peer-clear:enabled").wait_for()
                check("113.03" in loc(".peer-other").first.inner_text(), "local comparison")
                if width == options.width[0] and language == "zh":
                    with page.expect_download() as pending:
                        loc("#download").click()
                    with tempfile.TemporaryDirectory() as work:
                        target = Path(work) / "export.json"
                        pending.value.save_as(target)
                        published = json.loads(loc("#records").text_content())
                        check(json.loads(target.read_bytes()) == published, "export changed with imported receipt")
                loc("#peer-clear").press("Enter")
                for bad in [b'{"extra":1}', data.replace(b"113.02734375", b"115.02734375", 1),
                            data[:-1] + b',"runs":[]}', b" " * 32769]:
                    loc("#peer-file").set_input_files({**file, "buffer": bad})
                    loc("#peer-error:not(:empty)").wait_for()
                    check(loc("#peer-clear").is_disabled(), "refused receipt")
                    loc("#peer-example").press("Enter")
                    loc("#peer-clear").press("Enter")
                layout()
                print(engine.name, language, width, "all six views passed", flush=True)
            page.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--browser", nargs="+", default=["chromium", "firefox", "webkit"],
                     choices=("chromium", "firefox", "webkit"))
    cli.add_argument("--width", type=int, nargs="+", default=[1280, 390, 320])
    cli.add_argument("--file", type=Path, default=ROOT / "index.html")
    cli.add_argument("--capture", type=Path)
    options = cli.parse_args()
    with sync_playwright() as pw:
        for item in options.browser:
            run(getattr(pw, item), options.file.resolve().as_uri(), options)


if __name__ == "__main__":
    main()
