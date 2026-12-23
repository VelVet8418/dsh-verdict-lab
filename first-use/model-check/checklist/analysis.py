"""Verify the paired code/checklist study. No model calls. Python 3.10+."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PLAN = "469461dbd58848305d3abf075212f2e0bb14b24ddcc71e44e02306827d4ea020"
SENTINEL = "939faf3dd1"
PINS = {
    "first-use/model-check/analyze.py": "8d7e47cb50f4c71259292b4d8c263bba621afe2f145f2c15cec978b0800abefb",
    "first-use/model-check/fixtures.py": "0c26bf21b1ec9a76f936b5e9d5bde1b0d9caf898059883c87bcfcbaa2eb28987",
    "first-use/model-check/observations.json": "59c6c908b659bb5463db52eb1c1a1097ced47ccfbfe24b08f42694f6bf6835ff",
    "first-use/dispatch.py": "183b0011e5efb10b5b337f4c9cf5599ebea58a891d6a82b4b2f640421ab5e8c3",
    "blind/followup/guard.py": "32bd0ec64e2489661963f40ff8e1d12243415bed275725d843667219951dbdab",
}


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON key")
    return data


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def exact(x, options):
    return type(x) is int and x in options


def prepare(root):
    for name, pin in PINS.items():
        assert sha256((root / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == pin, name
    folder = root / "first-use/model-check"
    old = runpy.run_path(str(folder / "analyze.py"))
    data, jobs, pins = old["design"](root)
    previous = read(folder / "observations.json")
    assert old["summarize"](data, jobs, pins, previous)[0]["comparison"]["both_wrong"] == 1
    plan = runpy.run_path(str(HERE / "design.py"))["jobs"](root)
    assert sha256("".join(x["prompt_sha256"] for x in plan).encode("ascii")).hexdigest() == PLAN
    items = []
    for i, job in enumerate(jobs[::2]):
        a, b = plan[i*2:i*2+2]
        assert job["ids"] == a["ids"] == b["ids"]
        assert a["block"] == b["block"] == i+1 and set((a["arm"], b["arm"])) == {"C", "K"}
        for fresh in (a, b):
            assert fresh["expected"] == "".join(data[x]["expected"] for x in job["ids"])
            assert fresh["model"] == previous["model"] and fresh["limit"] == 3584
            assert fresh["system"] == old["fx"]["SYSTEM"]
            assert fresh["prompt"].splitlines()[-6:] == [
                old["fx"]["compact"](data[x]["fixture"]) for x in job["ids"]]
            assert old["digest"]([fresh[k] for k in ("system", "prompt", "model", "limit")]) == fresh["prompt_sha256"]
            if fresh["arm"] == "C":
                assert fresh["prompt_sha256"] == pins[2*i]
        for pos, key in enumerate(job["ids"], 1):
            case = data[key]
            items.append(dict(block=i+1, position=pos, first_arm=a["arm"], id=key, pair=case["pair"],
                              edit=case["edit"], expected=case["expected"],
                              previous_first=decision(previous["calls"][i*2], pos, case["expected"]),
                              previous_reverse=decision(previous["calls"][i*2+1], 7-pos, case["expected"])))
    assert {r["id"] for r in items if r["previous_first"] == r["previous_reverse"] != r["expected"]} == {SENTINEL}
    assert data[SENTINEL]["fixture"]["row"]["toolStatus"] == "failed"
    assert data[SENTINEL]["expected"] == "H" and len({r["id"] for r in items}) == 96
    assert all(sorted(r["expected"] for r in items if r["pair"] == i) == ["D", "H"] for i in range(1,49))
    return items, plan, previous


def decision(call, pos, expected):
    if "misses" in call:
        return {"H": "D", "D": "H"}[expected] if pos in call["misses"] else expected
    return "invalid" if "invalid_chars" in call else "failed" if call["failures"] else "unattempted"


def decode(obs, plan, items, previous):
    assert isinstance(obs, dict) and set(obs) == {"model", "ref", "calls"}
    assert all(obs[k] == previous[k] for k in ("model", "ref"))
    assert isinstance(obs["calls"], list) and len(obs["calls"]) == 32
    assert [r["block"] for r in items] == [1+i//6 for i in range(96)]
    requests = {}
    for i, (call, job) in enumerate(zip(obs["calls"], plan, strict=True)):
        assert type(call) is dict and exact(call["index"], [i]) and job["index"] == i
        assert call["prompt_sha256"] == job["prompt_sha256"], ("prompt", i)
        failures = call["failures"]
        assert type(failures) is list and all(exact(c, range(400, 600)) or exact(c, [0]) for c in failures)
        fields = set(call) - {"index", "prompt_sha256", "failures"}
        if fields == {"misses"}:
            misses = call["misses"]
            assert type(misses) is list and all(exact(p, range(1,7)) for p in misses)
            assert misses == sorted(set(misses))
        elif fields == {"invalid_chars"}:
            assert type(call["invalid_chars"]) is int and call["invalid_chars"] >= 0
        else:
            assert fields == set()
        first = 6 * (i//2)
        for pos, r in enumerate(items[first:first+6], 1):
            assert r["id"] == job["ids"][pos-1] and job["arm"] not in r
            r[job["arm"]] = decision(call, pos, r["expected"])
    for arm in "CK":
        records = [c for c, j in zip(obs["calls"], plan, strict=True) if j["arm"] == arm]
        history = Counter(x for c in records for x in c["failures"])
        valid = sum("misses" in r for r in records)
        invalid = sum("invalid_chars" in r for r in records)
        failed = sum("misses" not in r and "invalid_chars" not in r and bool(r["failures"]) for r in records)
        attempts = valid + invalid + sum(history.values())
        requests[arm] = dict(valid=valid, invalid=invalid, failed=failed, unattempted=16-valid-invalid-failed,
                             attempts=attempts, retries=attempts-valid-invalid-failed,
                             failed_attempts=dict(sorted(history.items())),
                             recovered=sum(bool(r["failures"]) and ("misses" in r or "invalid_chars" in r)
                                           for r in records), exact_blocks=sum(r.get("misses") == [] for r in records),
                             user_characters=sum(len(j["prompt"]) for j in plan if j["arm"] == arm))
    return requests


def arm_totals(items, arm):
    valid = [r for r in items if r[arm] in ("D","H")]
    h = [r for r in valid if r["expected"] == "H"]
    d = [r for r in valid if r["expected"] == "D"]
    counts = Counter(r["pair"] for r in valid)
    hits = Counter(r["pair"] for r in valid if r[arm] == r["expected"])
    return dict(valid=len(valid), hits=sum(hits.values()), should_hold=len(h),
                false_delivery=sum(r[arm] == "D" for r in h), should_deliver=len(d),
                false_hold=sum(r[arm] == "H" for r in d),
                complete_pairs=sum(v == 2 for v in counts.values()),
                pairs_both_correct=sum(v == 2 for v in hits.values()))


def compare(group, a="C", b="K"):
    """A positive delta means more correct predictions from b."""
    valid = [r for r in group if r[a] in ("H","D") and r[b] in ("H","D")]
    x = sum(r[a] == r["expected"] for r in valid)
    y = sum(r[b] == r["expected"] for r in valid)
    both = sum(r[a] == r[b] == r["expected"] for r in valid)
    # All scheduled inputs. If an arm has no prediction it can be wrong or right.
    total_a, total_b = (sum(r[k] == r["expected"] for r in group) for k in (a,b))
    missing_a, missing_b = (sum(r[k] not in ("H","D") for r in group) for k in (a,b))
    return dict(planned=len(group), shared=len(valid), hits_a=x, hits_b=y, delta=y-x,
                a_only=x-both, b_only=y-both, both_correct=both, both_wrong=len(valid)+both-x-y,
                possible_delta_min=total_b-total_a-missing_a, possible_delta_max=total_b+missing_b-total_a)


def subset(items):
    return dict(all_items=compare(items), hold=compare([r for r in items if r["expected"] == "H"]),
                deliver=compare([r for r in items if r["expected"] == "D"]))


def tabulate(items, requests):
    arms = {arm: arm_totals(items, arm) for arm in "CK"}
    paired = subset(items)
    for arm in "CK":
        assert requests[arm]["valid"] * 6 == arms[arm]["valid"]
    blocks = []
    for block in range(1,17):
        rows = [r for r in items if r["block"] == block]
        both = compare(rows)
        assert both["shared"] in (0,6)
        blocks.append(dict(block=block, first_arm=rows[0]["first_arm"], **both))
    shared = [r for r in items if r["C"] in ("H","D") and r["K"] in ("H","D")]
    common = {arm: arm_totals(shared, arm) for arm in "CK"}
    assert common["C"]["complete_pairs"] == common["K"]["complete_pairs"]
    checks = {}
    for key, letter in [("all_items", None), ("hold","H"), ("deliver","D")]:
        base = [r for r in shared if letter is None or r["expected"] == letter]
        ids = sorted({r["block"] for r in base})
        if len(ids) >= 2:
            deltas = [compare([r for r in base if r["block"] != b])["delta"] for b in ids]
            checks[key] = dict(blocks=len(ids), leave_one_min=min(deltas), leave_one_max=max(deltas))
    tool = [r for r in items if r["edit"] == "unfinished_tool"]
    assert len(tool) == 6 and sum(r["expected"]=="H" for r in tool) == 3
    assert [r["block"] for r in tool if r["expected"] == "H"] == [3, 11, 14]
    assert {r["first_arm"] for r in tool if r["expected"] == "H"} == {"K"}
    assert Counter((r["first_arm"], r["expected"]) for r in items) == {
        ("C","D"):24, ("C","H"):24, ("K","D"):24, ("K","H"):24}
    history = {k: compare(items, k, "C") for k in ("previous_first", "previous_reverse")}
    previously_right = [r for r in items if r["previous_first"] == r["previous_reverse"] == r["expected"]]
    assert len(previously_right) == 65
    report = dict(plan_sha256=PLAN, attempts=requests, observed=arms, common=common, paired=paired,
                  omit_one_shared_block=checks,
                  by_scheduled_first={a: subset([r for r in items if r["first_arm"] == a]) for a in "CK"},
                  earlier_vs_current_code=history, earlier_both_correct=subset(previously_right),
                  tool_subset=subset(tool), tracked=next(r for r in tool if r["id"] == SENTINEL))
    return report, blocks


def csv_text(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def ratio(a, b):
    return f"{a}/{b}" if b else "—"


def chinese(s):
    c, k = (s["observed"][a] for a in "CK")
    a, b = (s["attempts"][x] for x in "CK")
    data = s["paired"]
    h, d, all_items = (data[x] for x in ["hold", "deliver", "all_items"])
    track = s["tracked"]
    w = s["tool_subset"]["hold"]
    old = s["earlier_both_correct"]["all_items"]
    rep = s["earlier_vs_current_code"]["previous_first"]
    missing = 96 - all_items["shared"]
    pending = a["unattempted"] + b["unattempted"]
    partial = f"**有 {pending} 个计划请求尚未尝试，本页为中途快照。**\n\n" if pending else ""
    def move(group):
        return f"共同有效 {group['shared']} 条，C 命中 {group['hits_a']} 条，K 命中 {group['hits_b']} 条"
    def miss(group):
        return "，".join(f"{x} 误判 {group['shared'] - group['hits_' + y]} 条" for x,y in zip("CK","ab"))
    def trace(x):
        return {"H":"扣留", "D":"放行", "failed":"请求未恢复", "invalid":"整块无效",
                "unattempted":"尚未尝试"}[x]
    def statuses(x):
        return "、".join(f"{k} × {n}" for k, n in x["failed_attempts"].items()) or "无"
    def count(x):
        return " / ".join(str(x[y]) for y in ("valid","invalid","failed","unattempted"))
    def sensitivity():
        change = s["omit_one_shared_block"].get("all_items", {})
        if not change:
            return "共同有效的块不足两块，暂无法逐块剔除。"
        return (f"在 {change['blocks']} 个共同有效块中，每次剔除其中一块，K 减 C 的命中条数差"
                f"最小为 {change['leave_one_min']}，最大为 {change['leave_one_max']}。")
    return f"""# 给同一批回执换一份证据清单，会少放过多少失败记录？

[缺票的 12 条如何处理](MISSING.md) · [单条与六条对照](../batch/README.zh-CN.md)

{partial}[English](README.md) · [分组计划](design.py) · [本轮派生记录](observations.json) · [逐条对照](items.csv) · [逐块对照](blocks.csv) · [汇总](summary.json)

C 让模型阅读原始 Python 规则，K 让同一个模型阅读精简的逐项检查清单。**应扣留的 48 条中，共同有效 {h['shared']} 条，{miss(h)}。** 应放行的 48 条中，共同有效 {d['shared']} 条，{miss(d)}。前一组检查误放，后一组检查误扣。

{move(all_items)}。从 C 换到 K，有 {all_items['b_only']} 条由错变对，{all_items['a_only']} 条由对变错，{all_items['both_wrong']} 条两次都错。两种提示都使用相同的六条输入和排布。每条与前一轮中的同一条输入复用，本轮没有新增独立题目。

## 追踪上轮共同误放

[上轮](../README.zh-CN.md)中，第 3 块第 4 条 939faf3dd1 的 toolStatus 明确为 failed，参考规则要求扣留，两种顺序都放行。**本轮 C 的结果为{trace(track['C'])}，K 的结果为{trace(track['K'])}。** 该条事先已知，不能代表未见样本。

三个工具失败样本中，共同有效 {w['shared']} 条，{miss(w)}。逐条表中 unfinished_tool 的另外三条是配套正常输入，应当放行。上轮两种顺序都判对的 65 条也参加了对照，{move(old)}。

## 看清分母

| 各自可用的记录 | C 原代码 | K 清单 |
|---|---:|---:|
| 有效位置命中 | {ratio(c['hits'],c['valid'])} | {ratio(k['hits'],k['valid'])} |
| 已观察命中 / 计划位置 | {c['hits']}/96 | {k['hits']}/96 |
| 误放 / 应扣留 | {ratio(c['false_delivery'],c['should_hold'])} | {ratio(k['false_delivery'],k['should_hold'])} |
| 误扣 / 应放行 | {ratio(c['false_hold'],c['should_deliver'])} | {ratio(k['false_hold'],k['should_deliver'])} |
| 正常和改动两条都判对 / 完整对 | {ratio(c['pairs_both_correct'],c['complete_pairs'])} | {ratio(k['pairs_both_correct'],k['complete_pairs'])} |
| 全部六条判对 / 有效块 | {ratio(a['exact_blocks'],a['valid'])} | {ratio(b['exact_blocks'],b['valid'])} |
| 有效 / 无效 / 请求未恢复 / 未尝试块 | {count(a)} | {count(b)} |
| 请求总次数 / 其中重试 | {a['attempts']} / {a['retries']} | {b['attempts']} / {b['retries']} |
| 失败状态及次数 | {statuses(a)} | {statuses(b)} |
| 16 次计划用户提示合计字符 | {a['user_characters']:,} | {b['user_characters']:,} |

按共同有效条目对比时，排除有一侧或两侧无结果的 {missing} 条。若对缺失判断分别取最差和最好可能，全部 96 条中 K 减 C 的命中条数差在 {all_items['possible_delta_min']} 到 {all_items['possible_delta_max']} 之间。已观察的单侧有效结果在此计算中保留。此区间描述缺测影响，不代表统计置信度。

## 结果是否集中在少数块

{sensitivity()} 按预定先后拆开，先发 C 的组中{move(s['by_scheduled_first']['C']['all_items'])}。先发 K 的组中{move(s['by_scheduled_first']['K']['all_items'])}。两组各含 24 条应扣留、24 条应放行的输入。三个工具失败样本恰好都安排 K 在前（第 3、11、14 块），在这个小子集里无法单独比较先后影响。重试可以改变完成顺序。

另将本轮原代码 C 和上轮同序原代码相比，共同有效 {rep['shared']} 条，上轮命中 {rep['hits_a']} 条，本轮命中 {rep['hits_b']} 条。相同提示的重复结果用于看波动。时间、服务条件和生成随机性均可能变化，无法把差异全归因于清单。

## 设计与离线复核

继续用 glm-5.3-flash 和同一系统提示，令牌上限 3,584。复用 16 类改动各 3 对，共 48 对正常与单字段变体。同一对分在不同块。C 复用上轮首轮的 16 个用户提示，K 以简短英文规则替代源码，六行 JSON 逐字一致，未带期望标签、评测编号或配对索引。清单强调完成状态，同时改了长度、措辞和呈现形式，无法单独识别哪种因素起作用。用户提示共少 40,608 个字符，字符数不能用于折算令牌或计费。

固定每四块按 CK、KC、KC、CK 安排。输出去掉首尾空白后必须恰好为六个大写 D 或 H。D 表示放行，H 表示扣留。格式不合整块无效，不修补。失败状态 0 表示未记录到 HTTP 状态。仅 failures 记录失败尝试，misses 是从 1 起算的答错位置列表，invalid_chars 仅记无效输出长度。没有两者时根据是否有失败记录区分未恢复与未尝试。重试不增加独立题量。

这组输入和标签均依据已知合成规则构造。验证器用固定版[分发代码](../../dispatch.py)和[证据检查](../../../blind/followup/guard.py)重新核实每条标签，检查所有提示摘要，复算表格。它可以检查派生记录的内部一致性，无法证明在线服务实际返回过这些数据。该实验没有调用真实任务工具，也没有独立检验业务标签或线上准确率。

在本目录用 Python 3.10+ 标准库运行，无需联网。

~~~sh
python -I -B -S -X utf8 analysis.py --check
~~~
"""


def products(root, obs):
    items, plan, previous = prepare(root)
    requests = decode(obs, plan, items, previous)
    report, blocks = tabulate(items, requests)
    return {"summary.json": json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            "items.csv": csv_text(items), "blocks.csv": csv_text(blocks),
            "README.zh-CN.md": chinese(report)}


def main():
    if not __debug__:
        raise SystemExit("Enable assertions.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[2])
    parser.add_argument("--input", type=Path, default=HERE / "observations.json")
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--check", action="store_true", help="verify saved files without writing")
    args = parser.parse_args()
    files = products(args.root, read(args.input))
    for name, data in files.items():
        path = args.out / name
        if args.check:
            assert data == path.read_text(encoding="utf8"), name
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data.encode("utf8"))
    summary = json.loads(files["summary.json"])
    print("Verified", len(files), "derived files." if args.check else "outputs and wrote them.")
    print("Matched C/K", summary["paired"])
    print("Known tool failure", SENTINEL, summary["tracked"]["C"], summary["tracked"]["K"])


if __name__ == "__main__":
    main()
