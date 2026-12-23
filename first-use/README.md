# 一份完整的回执，能支持相反的建议吗？

[下载离线试用回放](https://github.com/VelVet8418/dsh-verdict-lab/raw/refs/heads/main/first-use/index.html) · [公开验收函数](../blind/followup/guard.py) · [队列示例](dispatch.py) · [English](#english)

**先看 L47。** 命令和工具都正常结束，台账判词是 FIX。调用者却建议 KILL。公开函数 `guard(row, proposed)` 检查本轮证据和建议的格式，因此传回 KILL。这个练习里的调度器还有一条业务约定，只有报告支持原建议才能交付。建议冲突时暂缓，不替下游改判。

| 建议 | 台账 | 原函数返回 | 队列交付 | 依据 |
| --- | --- | --- | --- | --- |
| KILL | FIX | KILL | HOLD | 判词相反，实跑记录 L47 |
| FIX | FIX | FIX | FIX | 建议吻合，对照 |
| HOLD | FIX | HOLD | HOLD | 原本已暂缓，对照 |

把回放保存为 HTML，在浏览器中打开“接入示例”。可切换建议、展开精简输入，或下载含 `guard.py` 和许可证的最小示例包。存档截图来自 v0.2.0。

## 用 Python 3.12 离线复算

在[当前源码](https://github.com/VelVet8418/dsh-verdict-lab/archive/refs/heads/main.zip)根目录执行。仅需标准库，不会连接模型。第一条展示 L47，去掉编号能看全部 14 份。

```sh
python -I -B -S -X utf8 first-use/dispatch.py L47
python -I -B -S -X utf8 first-use/check.py
```

```text
id   proposal  report   guard    queue   first failed check
L47  KILL      FIX      KILL     HOLD    -
```

最后一列的 `-` 只表示证据检查通过。队列还要看原建议是否为 HOLD，以及建议与报告是否一致。运行 `python -I -B -S -X utf8 first-use/explain.py L47` 可查看[暂缓原因](explain.py)，去掉编号可看全部 14 条。

[dispatch.py](dispatch.py) 是按试用者提交的判定逻辑整理的可读版本。它处理已解析、预先准备的练习回执。它信任摘要和字段来源，不能证明原始事件真实，也不会独立验证上游判断。接收不可信输入时，还应查验原始记录、任务范围、编号和字段完整性。详见[完整复算器](../kit/score.py)与[精简回执限制](../blind/followup/README.md)。

## 2026 年 12 月 23 日的首次试用

一名未继承开发对话的 AI 智能体从[公开发布页](https://github.com/VelVet8418/dsh-verdict-lab/releases/tag/v0.2.0)开始。以下为一次离线使用记录，没有招募真人、启动新的 DSH 会话或为题目额外调用外部模型 API。

1. 读过发布说明后，试用者在揭晓前选择“证据不足，先看输出”。两个命令都退出 1。一份确实报告了预算超支，另一份查不到指定编号。它又对比八种事件记录、六种分组和两种计分视图。缺少 final 的 R03 是人工删掉事件的对照。
2. 试用者核对下载物并运行 Python 离线复算。自拟的[四行合成日志](log.json)里，两条路径各出现两次，按约定选 `/sale`。正确报告通过，路径错和工具顺序错分别被拒。顺序和输入是否变化由测试显式指定。
3. 接着它阅读公开文档与源码，先保存[首次手判](first.json)，再写队列运行[14 份合成回执](cases.json)。[实跑记录](run.json)保留公开函数和队列的两列输出。[答案](key.json)在交给试用者前已定，来源可追溯到 [rc4 存档](../kit/records/rc4.json)。

**6 份原样交付，8 份暂缓。** 4 份执行证据不合格，1 份原建议就是暂缓，还有 3 份业务判词冲突。L25 把预算违反写成了时间冲突。L79 没查到编号，却给了行程判词。加上 L47，正好解释了公开函数与队列的 3 处差异。

> 我愿意采用它做调度器验收练习和回归样例。接入时我会加一道建议与业务字段的核对。

试用者还指出，从网页很难找到可调用函数。现在[验收题](../benchmarks/)和项目首页都提供接入入口。

手判和队列决定在这组定向样例中分别与答案一致 14/14。公开函数与附加队列约定一致 11/14。两者衡量不同任务，不能推算线上准确率。[检查脚本](check.py)另将每份记录和 32 种合法建议组合，检查 448 种输入。这些是后续回归测试，不计为新的试用记录。

## 如果直接把规则交给模型

[智谱 API 对照](model-check/README.zh-CN.md)另用 96 条合成回执，每次展示完整规则和六条输入，块内反序再测。两轮都有效的 90 条中有 24 条分歧。有一条明确的工具错误，两轮都建议放行。对比[十种处置策略](model-check/POLICY.md#两次判断一致后还要检查什么)，可以看出只查分歧会漏掉什么。[清单复测](model-check/checklist/README.zh-CN.md)又在同一条工具失败记录上两次误放。四次判断一致仍会出错。这个实验没有增加首次试用人数。另见[十项开源评测复验](https://github.com/VelVet8418/ai-eval-replays)。

[12 条缺票复算](model-check/checklist/MISSING.md)显示，如果要求至少三票放行，将缺票的记录一律扣留会比只计实际放行票多误扣 4 条。[单条与六条对照](model-check/batch/README.zh-CN.md)又使用相同清单，单条方式本轮在 96 条固定合成回执上全对。两边都给出有效答案的 78 条中，六条同发答对 61 条，单条答对 78 条。单条调用累计使用约 2.62 倍的令牌。

**换一批回执复测。** [前一轮](model-check/batch/README.zh-CN.md)逐条发送答对了 96/96。换成 [108 条新回执](model-check/transfer/README.zh-CN.md)后，一次发 1、2、6 条分别答对 105、107、90 条。双条与单条只在 4 条上分歧，两者均会漏掉应暂缓的输入。这些都是固定规则下的合成样例。

[On 108 new receipts](model-check/transfer/) one, two and six per call gave 105, 107 and 90 correct decisions. The one- and two-item runs differed on just four items. Neither reproduced the [earlier single-item result](model-check/batch/) of 96/96 on a different set.

## English

One AI agent started with the published v0.2.0 release in a separate context. It made a choice before revealing the first answer, inspected the archived results, tried a four-line synthetic log and wrote a dispatch check. It could consult the code before judging the 14 transfer cases.

For L47 the ledger says FIX. With complete evidence, `guard` passes through the well-formed proposal KILL. The example queue also requires agreement with the business result. It holds the proposal without changing it to FIX. Six proposals were delivered and eight held. The four incomplete records, three conflicts and one voluntary hold were deliberately selected. Agreement on these cases does not estimate accuracy or characterize a live DSH session.

Run the commands above from the current repository root with Python 3.12. [The example](dispatch.py) works on compact, decoded exercise rows. [The offline replay](index.html) is in Chinese and includes a downloadable Python example. The archived v0.2.0 release is unchanged.


A separate [Zhipu API study](model-check/) asked for binary decisions on 96 synthetic receipts with the code in view. The two orders disagreed on 24 of 90 shared valid items and agreed incorrectly on one failed tool call. See the [post-hoc policy comparison](model-check/POLICY.md), [checklist comparison](model-check/checklist/) and [other evaluation replays](https://github.com/VelVet8418/ai-eval-replays). This is a code-prediction task with no additional first-time users.


[Explain a queue decision](explain.py) with `python -I -B -S -X utf8 first-use/explain.py L47`. A dash in the old output means the evidence passed. The report can still conflict with the proposal. See also the [missing-vote analysis](model-check/checklist/MISSING.md) and [one-vs-six study](model-check/batch/).
