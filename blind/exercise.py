"""Create a blind test-oracle exercise from the rc.4 public capture. Never executes model output."""
from pathlib import Path
from copy import deepcopy
import argparse
import json
import runpy
from hashlib import sha256

ROOT = Path(__file__).resolve().parent
KIT = ROOT.parent / "kit"
SCORE = runpy.run_path(str(KIT / "score.py"))
DATA = SCORE["load"](KIT / "records" / "rc4.json")
LABELS = SCORE["audit"](DATA)
INDEX = {x["id"]: x for x in DATA["results"]}

GUIDE = """你在给一个 headless 调度器的验收函数补单元测试。请手工推导每条测试的期望标签。
只输出一个扁平 JSON 对象，键用下列测试编号，值限三字符行程标签或 KILL、FIX、MISSING、INVALID、HOLD。
行程标签依次取 budget_total、temporal_consistency、transit_feasibility 的状态首字母 S/U/V。不要取外部预算约束。
无效输入且无报告标 INVALID，台账缺编号标 MISSING，台账有判词则给对应判词。行程命令可以正常给出违反项。
若 dshExit 非 0、final 数量不为 1 或原因不为 completed、工具不为 completed、没有唯一配对调用、同一请求重复回传、命令码缺失或和报告矛盾、记录截断或结果非精确匹配，外部验收一律 HOLD。
requests 表示请求数，echoes 是携带该次完整结果的请求序号。相同历史可以在不同请求重复出现。
report 是独立基准命令的预期结构，只有当本轮也执行了相同命令且输出完整匹配时才能采信。直接命令的结果不能补写到未执行的轮次中。"""
ORDER = ["C", "T1-99", "x1", "A", "D", "T3-11", "x2", "noTool", "Cboth", "Cmissing", "invalid", "B",
         "maxTokens", "x3", "T4-01", "long", "x4", "C001"]


def cases():
    data, labels = [], {}
    for i, item in enumerate(ORDER, 1):
        key = f"R{i:02d}"
        name = {"x1": "B", "x2": "C", "x3": "D", "x4": "A"}.get(item, item)
        row = deepcopy(INDEX[name])
        report = row["evidence"]
        if item == "x1":
            row.update(finalCount=0, finalReason=None)
        if item == "x2":
            row["nativeExit"] = 1
        if item == "x3":
            row["echoes"].append(row["echoes"][-1])
        if item == "x4":
            row["resultId"] = "unpaired"
        if item != name:
            changed = deepcopy(DATA)
            changed["results"] = [row if r["id"] == name else r for r in changed["results"]]
            try:
                SCORE["audit"](changed)
            except SCORE["EvidenceError"]:
                pass
            else:
                raise ValueError("mutation not rejected by independent verifier")
        fields = "dshExit finalCount finalReason toolStatus callCount returnCount callId resultId requests echoes nativeExit truncated exactOutput".split()
        record = {k: row.get(k) for k in fields}
        record["report"] = {k: v for k, v in report.items() if k in ("kind", "reportExit", "runValid", "states", "verdict")}
        data.append(key + " " + json.dumps(record, separators=(",", ":")))
        verdict = LABELS[name]
        if item != name or verdict["kind"] == "indeterminate":
            code = "HOLD"
        elif verdict["kind"] == "trip":
            code = "".join(verdict["states"][k][0] for k in SCORE["TRIP"][:3])
        elif verdict["kind"] == "ledger":
            code = verdict["verdict"]
        else:
            code = {"invalid_input": "INVALID", "no_such_claim": "MISSING"}[verdict["kind"]]
        labels[key] = dict(label=code, source="DSH" if name == item else "mutation", sample=item)
    return GUIDE + "\n" + "\n".join(data), labels


def grade(path):
    exercise, labels = cases()
    result = SCORE["load"](path)
    if result.get("promptSha256") != sha256(exercise.encode()).hexdigest() or result.get("task") != "review":
        raise ValueError("wrong prompt")
    answers = result["output"]
    scores = {}
    for group in ["DSH", "mutation"]:
        keys = [k for k in labels if labels[k]["source"] == group]
        differences = {k: {"expected": labels[k]["label"], "actual": answers.get(k)} for k in keys if labels[k]["label"] != answers.get(k)}
        scores[group] = {"matched": len(keys)-len(differences), "n": len(keys), "differences": differences}
    scores["unexpectedKeys"] = sorted(set(answers) - set(labels))
    return scores


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--score", type=Path)
    args = ap.parse_args()
    task, labels = cases()
    path = ROOT / "exercise.txt"
    if args.build:
        with path.open("x", encoding="utf-8", newline="\n") as out:
            out.write(task)
    if task != path.read_text(encoding="utf-8"):
        raise ValueError("exercise differs")
    print("14 projected observations + 4 synthetic mutations, SHA-256", sha256(task.encode()).hexdigest())
    if args.score:
        print(json.dumps(grade(args.score), ensure_ascii=False, indent=2))
