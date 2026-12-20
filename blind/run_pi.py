"""Run a bounded software testing exercise in Pi. Only explicit --live invokes the Coding Plan."""
from __future__ import annotations

import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parent
PROVIDER = "zai-coding-cn"
BASE = "https://open.bigmodel.cn/api/coding/paas/v4"
MODELS = ["glm-5.3-flash", "glm-5.2"]
LOG_HASH = "48f46a29b1b97ea787b7b1ccac91444e6b88b1d46d467aca914b658719b25081"


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def sha(txt):
    return sha256(txt.encode("utf-8")).hexdigest()


def check(c, why):
    if not c:
        raise ValueError(why)


def unique(pairs):
    check(len(pairs) == len(dict(pairs)), "duplicate output key")
    return dict(pairs)


def task_for(name):
    if name == "files":
        return (ROOT / "log-task.txt").read_text(encoding="utf-8").strip()
    if name == "log":
        body = (ROOT / "access.log").read_bytes()
        check(sha256(body).hexdigest() == LOG_HASH, "fixture changed")
        return """Implement the output fixture for a JSON reporting utility. Return ONLY the literal JSON
content of report.json as an object. Each non-empty line below is <ip> <method> <path> <status>.
Use exactly these keys: total (number of non-empty log lines), uniqueIps (number of distinct ip
values), topPath (most frequent path, with ties broken by lexicographically smallest). Use all statuses.
access.log:
""" + body.decode().strip()
    return (ROOT / "exercise.txt").read_text(encoding="utf-8").strip()


class Local(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        check(self.path == "/v4/chat/completions", "path")
        check(self.headers.get("Authorization") == "Bearer local-test-only", "unexpected local auth")
        files = self.server.files
        check((files and len(payload["tools"]) == 2) or (len(payload["messages"]) == 2 and not payload.get("tools")), "unexpected context")
        user = payload["messages"][1]["content"]
        text = user if type(user) is str else user[0]["text"]
        check(text.replace("\r\n", "\n") == self.server.exercise, "payload changed")
        check(not any(w in dump(payload).lower() for w in ("users/", "users\\", "desktop/", "current working directory")),
              "unexpected file path")
        self.server.checked += 1
        chunks = []
        d1, why = {"role": "assistant", "content": '{"local":true}'}, "stop"
        if files and self.server.checked < 3:
            read = self.server.checked == 1
            name = "read_access_log" if read else "write_report_json"
            params = {} if read else {"content": '{"local":true}'}
            d1 = dict(role="assistant", tool_calls=[{"index": 0, "id": f"case-{self.server.checked}",
                      "type": "function", "function": dict(name=name, arguments=dump(params))}])
            why = "tool_calls"
        for d, reason in [(d1, None), ({}, why)]:
            chunks.append("data: " + dump(dict(id="local", object="chat.completion.chunk", created=1,
                                             model=payload["model"], choices=[dict(index=0, delta=d, finish_reason=reason)])))
        data = ("\n\n".join(chunks) + "\n\ndata: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run(args, cwd, prompt, local):
    node = shutil.which("node")
    cli = args.cli.resolve()
    pkg = json.loads((cli.parent.parent / "package.json").read_text(encoding="utf-8"))
    check(pkg["name"] == "@earendil-works/pi-coding-agent" and pkg["version"] == "0.74.2", "Pi 0.74.2 required")
    if not local:
        check("ZHIPU_API_KEY" in os.environ, "Coding Plan environment variable missing")
    home = cwd / "agent"
    home.mkdir()
    config = dict(baseUrl=BASE if not local else f"http://127.0.0.1:{local.server_port}/v4",
                  api="openai-completions", apiKey="ZAI_CODING_CN_API_KEY",
                  compat=dict(supportsDeveloperRole=False, supportsReasoningEffort=False,
                              supportsStore=False, thinkingFormat="zai"),
                  models=[dict(id=args.model, name=args.model, reasoning=False, input=["text"],
                               contextWindow=65536, maxTokens=4096)])
    (home / "models.json").write_text(dump({"providers": {PROVIDER: config}}), encoding="utf-8")
    (home / "settings.json").write_text(dump({"retry": {"enabled": False}, "compaction": {"enabled": False}}), encoding="utf-8")
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "WINDIR", "ComSpec", "PATHEXT", "OS", "ProgramFiles")
           if k in os.environ}
    env.update({k: str(cwd) for k in ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA")})
    env.update(dict(PI_CODING_AGENT_DIR=str(home), PI_OFFLINE="1", PI_TELEMETRY="0", DO_NOT_TRACK="1",
                    OTEL_SDK_DISABLED="true", NO_COLOR="1", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                    EXPECTED_MODEL=args.model, APPROVED_FIXTURE_SHA256=sha(prompt),
                    ZAI_CODING_CN_API_KEY="local-test-only" if local else os.environ["ZHIPU_API_KEY"]))
    files = args.task == "files"
    if files:
        shutil.copyfile(ROOT / "access.log", cwd / "access.log")
    cmd = [node, str(cli), "--offline", "-p", "--mode", "json", "--no-session", "--no-builtin-tools" if files else "--no-tools",
           "--no-extensions", "--no-skills", "--no-prompt-templates", "--no-themes", "--no-context-files",
           "-e", str(ROOT / ("log-tools.mjs" if files else "only-fixture.mjs")), "--system-prompt", "Review the supplied coding exercise only.",
           "--provider", PROVIDER, "--model", args.model, "--thinking", "off"]
    start = time.monotonic()
    p = subprocess.run(cmd, input=prompt, env=env, cwd=cwd, encoding="utf-8", errors="replace",
                       capture_output=True, timeout=180)
    summary = dict(task=args.task, source="local-check" if local else "Pi Coding Agent", pi=pkg["version"],
                   model=args.model, promptSha256=sha(prompt), seconds=round(time.monotonic() - start, 1), cliExit=p.returncode)
    events = []
    for line in p.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    messages = [i["message"] for i in events if i.get("type") == "message_end"
                and i.get("message", {}).get("role") == "assistant"]
    if files:
        tools = [i for i in events if i.get("type") == "tool_execution_start"]
        results = [i for i in events if i.get("type") == "tool_execution_end"]
        check(all(i["toolName"] in ("read_access_log", "write_report_json") for i in tools), "unexpected tool")
        summary.update(tools=[i["toolName"] for i in tools],
                       paired=[i.get("toolCallId") for i in tools] == [i.get("toolCallId") for i in results]
                       and len(set(i.get("toolCallId") for i in tools)) == len(tools) and
                       all(i.get("toolCallId") and not i.get("isError") for i in results))
        before = sha256((cwd/"access.log").read_bytes()).hexdigest()
        check(before == LOG_HASH, "input changed")
        report = cwd / "report.json"
        if report.exists():
            raw = report.read_bytes()
            summary.update(reportSha256=sha256(raw).hexdigest(), inputSha256=before)
            try:
                obj = json.loads(raw, object_pairs_hook=unique)
                check(type(obj) is dict and len(raw) <= 4096, "unexpected report")
                summary["output"] = obj
            except (ValueError, UnicodeError):
                summary["fileError"] = "invalid-json"
    if p.returncode or not messages or (not files and len(messages) != 1) or messages[-1].get("stopReason") != "stop":
        details = (p.stderr + " " + " ".join(str(i.get("errorMessage", "")) for i in messages)).lower()
        summary["failure"] = "payload_guard" if p.returncode == 78 else next(
            (k for k in ["429", "401", "403", "404", "400", "500", "502", "503", "quota", "timeout", "authentication",
                          "invalid model", "not found", "invalid config", "connection", "model", "unsupported"] if k in details),
            "no_single_stop")
        summary["assistantEnds"] = len(messages)
        if local:
            summary["events"] = list(dict.fromkeys(i.get("type") for i in events))
        return summary
    if files:
        check(all(m["model"] == args.model and m["provider"] == PROVIDER for m in messages), "unexpected route")
        summary.update(provider=PROVIDER, turns=len(messages), stop=messages[-1]["stopReason"],
                       tokens={k: sum(m.get("usage", {}).get(k, 0) for m in messages)
                               for k in ("input", "output", "cacheRead", "cacheWrite")})
        if local:
            check(summary.get("output") == {"local": True} and local.checked == 3 and summary["paired"]
                  and summary["tools"] == ["read_access_log", "write_report_json"], "local replay failed")
        elif "output" in summary:
            dest = args.live.with_suffix(".report.json")
            with dest.open("xb") as fp:
                fp.write((cwd / "report.json").read_bytes())
        return summary
    m = messages[0]
    check(m["model"] == args.model and m["provider"] == PROVIDER, "unexpected route")
    check(not any("tool" in i.get("type", "") for i in events), "unexpected tool activity")
    answer = "".join(b["text"] for b in m["content"] if b.get("type") == "text").strip()
    summary.update(provider=m["provider"], stop=m["stopReason"], toolCalls=0,
                   tokens={k: m.get("usage", {}).get(k) for k in ("input", "output", "cacheRead", "cacheWrite")})
    try:
        result = json.loads(answer, object_pairs_hook=unique)
    except ValueError:
        summary.update(failure="not_strict_json", answerLength=len(answer),
                       fenced=answer.startswith(chr(96)*3), hasObject="{" in answer and "}" in answer)
        if summary["fenced"] and answer.endswith(chr(96)*3):
            inner = answer.split("\n", 1)[-1][:-3].strip()
            try:
                box = json.loads(inner, object_pairs_hook=unique)
                if type(box) is dict and len(dump(box)) <= 1500:
                    summary["fencedObject"] = box
            except ValueError:
                pass
        return summary
    if local:
        check(result == {"local": True} and local.checked == 1, "mock not reached")
    elif args.task == "log":
        check(type(result) is dict and len(dump(result)) <= 600, "unexpected shape")
    else:
        check(type(result) is dict and len(dump(result)) <= 1500, "unexpected shape")
    summary["output"] = result
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cli", type=Path)
    ap.add_argument("task", choices=["log", "review", "files"])
    ap.add_argument("--model", default=MODELS[0], choices=MODELS)
    ap.add_argument("--live", type=Path, metavar="NEW_JSON")
    args = ap.parse_args()
    if args.live:
        check(not args.live.exists() and not args.live.with_suffix(".report.json").exists(), "use a new output name")
    prompt = task_for(args.task)
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".pi-check-") as tmp:
        cwd = Path(tmp)
        with HTTPServer(("127.0.0.1", 0), Local) as server:
            server.checked, server.exercise, server.files = 0, prompt, args.task == "files"
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                pilot = run(args, cwd, prompt, server)
            finally:
                server.shutdown()
                thread.join()
            print("Local preflight", dump(pilot), flush=True)
            if "failure" in pilot:
                return 2
        if not args.live:
            return 0
        task = cwd / "live"
        task.mkdir()
        try:
            summary = run(args, task, prompt, None)
        except subprocess.TimeoutExpired:
            summary = dict(task=args.task, model=args.model, promptSha256=sha(prompt), failure="process_timeout")
        with args.live.open("x", encoding="utf-8") as fp:
            fp.write(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
        print("Pi exercise", dump({k: v for k, v in summary.items() if k != "output"}))
        return int("failure" in summary)


if __name__ == "__main__":
    raise SystemExit(main())
