# 同一个 1，应该保留哪份报告？

非官方 · AI 辅助编写和实测 · Windows · 2026-12-20

| 实际命令或对照 | DSH / final | 工具 | 命令码 | 可以据此说什么 |
| --- | --- | --- | --- | --- |
| B，TripVerify | 0 / completed | completed | 1 | 有完整报告。第一张票 80 元，已超过 79 元预算。 |
| T1-99，cite-or-die | 0 / completed | completed | 1 | 台账没有这个编号，无判词。 |
| T3-11，cite-or-die | 0 / completed | completed | 0 | 台账判词 KILL。仅表示台账里的结论，不验证现实政策。 |
| long，18 个活动 | 0 / completed | completed | 事件缺尾 | 暂缓。回环服务看到了完整结果，仅凭 JSONL 无法复核。 |
| noTool，预设只回答 | 0 / completed | 没有调用 | 无 | 命令未执行。另一份独立命令结果不能补到这一轮。 |
| maxTokens，预设达上限 | 1 / max-tokens | 没有调用 | 无 | 终态不符合要求。即便助手有文本也暂缓。 |

这补充了 [#16104 的现有答复](https://github.com/deepseek-ai/deepseek-harness/discussions/16104#discussioncomment-20546789)。先看同一会话的唯一终态，再查命令与工具结果、检查报告类型，最后套用具体工具的约定。需要报告才能验收时，缺失、截断和相互矛盾都停在“无法判定”。[工具事件](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/bundle/headless/src/json-stream.ts#L282-L298)没有单独的原生命令码。本例自己输出标记并对照独立子进程。

## 一条命令看存档

在本目录运行，Python 3.12+ 标准库即可。这里不用 DSH、模型、密钥或网络。

```sh
python -I -B -X utf8 score.py
```

[rc.4](records/rc4.json) 和 [rc.2](records/rc2.json) 各包含两个启动对照及 18 项观测。每版有 13 份可判读结果、2 份明确无报告的错误和 3 份按要求暂缓的边界结果。[独立命令](records/direct.json) 有 16 份，含 long 的全长结果。评分器退出 0 表示固定样例的观测与预期一致，退出 2 表示证据缺失或不一致。它不能证明任意输入都通过，也不能从脱敏摘要重建完整会话。

```sh
python -I -B -X utf8 score.py records/rc2.json --json
python -I -B -X utf8 test_score.py
python -I -B -X utf8 grid.py
node test_evidence.mjs
```

每版对同一套 85 个合成变异分别测试。包括缺 final、无有效报告、错 ID、命令码错位、错误类型冒充数值、同名输入替换、被截断的位置不符。允许约束重排和不同请求重复历史。最后一条需 Node 24，另测 15 个回传冲突及报告提取。合成变异不表示上游曾产生这些错误。

## 一分钱和一分钟

[项目级 Skill](project/.dsh/skills/verify-results/SKILL.md) 和[合成输入](project/)供练习。运行器只把技能和当前一份行程放入隔离项目。台账题只复制公共演示所需文件。评分器、参考摘要和其他题都留在外面。

| 输入 | 预算 budget_total | 时间 temporal_consistency | 交通 transit_feasibility | Python |
| --- | --- | --- | --- | ---: |
| [A](project/A.json) · 已知 80，上限 80，还有票价未知 | 未定 | 满足 | 未定 | 0 |
| [B](project/B.json) · 上限 79 | 违反 | 满足 | 未定 | 1 |
| [C](project/C.json) · 第二张明确为零 | 满足 | 满足 | 未定 | 0 |
| [D](project/D.json) · 10:30 开始，重叠 30 分钟 | 未定 | 违反 | 未定 | 1 |
| [C001](project/C001.json) · 第二张变成 0.01 | 违反 | 满足 | 未定 | 1 |
| [Cboth](project/Cboth.json) · 超支且重叠 1 分钟 | 违反 | 违反 | 未定 | 1 |
| [Cmissing](project/Cmissing.json) · 缺开始时间 | 满足 | 未定 | 未定 | 0 |
| [invalid](project/invalid.json) · 空对象 | 无报告 | 无报告 | 无报告 | 64 |

B78、C79、D1059 分别只下调预算、第一张票和重叠时长。按原文件名运行，六项状态、计划 ID、规则摘要和命令码可全部保持不变。若评分器用案例名回填金额或分钟数，仍然会说错。A1100 的两个区间刚好相接，时间满足，交通依然未定。

独立预期限定在同一天、不同展台、非负人民币价格和本组已知的时间格式。按十进制金额先求已知费用下界，用半开时间区间计算重叠。`budget_conformance` 对应外加预算，本组不适用。没有路线与开放时间数据。TripVerify 的 0 允许未定，1 需在有效报告里查明违反项。判词按 `constraint_id` 读取。[CLI 来源](https://github.com/VelVet8418/tripverify/blob/0067f85cb3e4525d2415bb4e92e77bf403d08436/src/tripverify/cli.py) · [台账演示来源](https://github.com/VelVet8418/cite-or-die/blob/41901a0614ffc6d47b5c9cf0420be3de99465ad9/scripts/check_run.py)

**请另一位开发者试一次。** 装好以下 Python 依赖后运行 `python -I -B -X utf8 one_change.py`。它在临时副本将 C 的第二张票从 0 改成 0.01，期待只有预算和退出码改变。请回传系统、包版本和四行前后差异。不要发送会话或环境配置。

## 只看退出码，最多能判对几次？

[270 个固定输入](records/grid.json)各占一票，目标是同时还原预算和时间的有序二元状态。预算和首票各取 79.99、80、80.01 元，第二票取未知、0、0.01、0.02、1，第二场取 10:30、10:59、11:00、11:01、13:00、未知。每条只给指定字段，不给样例编号、顺序或其他特征。把可见字段完全相同的样例放在一起，即使事后知道整组分布，也只能为这一组选一个最常见答案。

| 可用字段 | 事后最多判对 | 必错至少 |
| --- | ---: | ---: |
| TripVerify 命令码 | 117 | 153 |
| 命令码和外加预算约束 | 117 | 153 |
| 命令码和满足、违反、未定总数 | 250 | 20 |
| 命令码和预算判定 | 167 | 103 |
| 命令码和时间判定 | 214 | 56 |
| 预算和时间的具名判定 | 270 | 0 |

退出 0 组最多 30 个，退出 1 组最多 87 个。给总数后仍有 87 个预算违反、时间满足和 20 个预算满足、时间违反混在同组。这是封闭样例的上限，不能外推为线上错误率。实际执行了 270 次 TripVerify CLI 入口，与整数分和时间规则比较 810 项。另对九种状态组合各选一次新 Python 进程核对。

## 重跑命令和真实宿主

Windows x64，PowerShell 7、Git、Node 24.22.3。实测 Python 3.12.4、TripVerify 0.3.0、Pydantic 2.14.4。先在本目录外准备公开依赖，首次安装需要网络。如已有环境，直接改用本机路径。

```powershell
$deps = Join-Path (Split-Path (Split-Path $PWD.Path)) 'verdict-deps'
py -3.12 -m venv "$deps\py"
$py = "$deps\py\Scripts\python.exe"
& $py -m pip install tripverify==0.3.0 pydantic==2.14.4
npm install --prefix "$deps\runtime" --ignore-scripts --no-audit --no-fund @deepseek-ai/dsh@0.3.0-rc.4
$cli = "$deps\runtime\node_modules\@deepseek-ai\dsh\lib\bin.js"
$ledger = "$deps\ledger"
git clone --no-checkout https://github.com/VelVet8418/cite-or-die.git $ledger
```

准备好后，仅本机回环。使用新输出文件名，避免覆盖历史。

Windows 上，运行器在系统临时目录和本目录中选择路径较短的一处，新建独立工作目录。每个宿主都有自己的 `LOCALAPPDATA`。本机曾在这个路径较长时观察到宿主在首次请求前退出。如遇相同现象，可在新的 PowerShell 窗口中将 `TEMP` 和 `TMP` 指向一个较短的可写目录再试。这个单机观察不能确定原因或通用长度上限。

```powershell
& $py -I -B -X utf8 grid.py --run
node replay.mjs --direct $cli $py $ledger direct-new.json
node replay.mjs --all $cli $py $ledger host-new.json
```

`--direct` 只执行固定命令，不启动 CLI。`--controls` 只做启动对照和 B、long、noTool、maxTokens 四例，输出后不自动评分。`--all` 启动全新进程并自动评分。旧版用已安装的 rc.2 `dsh.exe` 替换 `$cli`。运行器只接受两个实测版本。没有支出模型额度。

1. 显式调用前先验证目录简介，普通提及不注入正文。独立的常量命令对照检查 shell 输出。只接受干净输出或本机已确认的[两行精确诊断](../windows-text/)。未丢弃任意 stderr。
2. 在每个新项目和隔离主目录中用只读模式、禁止审批、假值和 [DSH 官方模拟服务](vendor/mock.ts)执行。组件使用 [9e7a095 的 MIT 许可](vendor/LICENSE)，两版共用这个 mock。`source` 标识 mock 的提交，`runtime` 由各 CLI 的 `--version` 获取。工具选择和终态文本都是脚本预设。
3. 在非持久 pwsh 内紧跟原生命令记录 `$LASTEXITCODE`，明确传出进程码。独立命令使用预先列出的 Python argv，不执行回应中的命令文本。比较完整输出、诊断、必要的非零标记和命令原文。每个会话独立对齐 callId，要求随后同一请求里先有匹配的 assistant/tool_use，后有唯一 user/tool_result。不同测试间不共享 ID。
4. [投影上限](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/bundle/headless/src/json-stream.ts#L15-L19)为每字符串 8,192 字节，事件另有限额。实测 long 的 `tool_result.truncated=true`，结果字符串恰为 8,192 个 UTF-8 字节。统一换行并去尾换行后，前缀长 7,962，完整期望长 11,011。模拟服务第三次请求含完整正文。这不说明模型端也被截断。
5. 摘要中的 `evidence` 和 `directExit` 来自独立进程。`nativeExit` 来自工具正文。缺命令或缺尾部时不能把前者当成本轮结果。输入、来源、完整报告指纹和输出长度在[固定基线](data/pins.json)中锁定。哈希用于发现变化，不是业务判断或真实性保证。只支持这组固定输入，不给任意新任务评分。

未测其他操作系统、持续终端、并发调度、第三方复现、DSH 接入真实模型或文件写入被拒场景。真实编码模型的单独练习见[独立判读](../blind/)。
