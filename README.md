# DSH Verdict Lab

**非官方 DeepSeek Harness 复现实验 · Windows 与 Linux · AI 辅助开发与复核**

[下载当前基准页](https://github.com/VelVet8418/dsh-verdict-lab/raw/refs/heads/main/benchmarks/index.html) · [v0.2.0 中英双语基准页](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.2.0/dsh-benchmarks.html) · [下载 270 例互动页](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.2.0/dsh-verdict-lab.html) · [v0.2.0 源码与数据 ZIP](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.2.0/dsh-verdict-lab-v0.2.0.zip) · [v0.2.0 SHA-256](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.2.0/SHA256SUMS)

把任一 HTML 保存到本地，双击即可使用。基准页可以逐对比较、查看失败进程、导出内置数据，并在本机打开一份脱敏计时回执。各页面都能断网使用，无需账号。试用回放和新版验收题入口在当前主分支，v0.2.0 发布包保留试用时的原貌。

**A faster replay can still miss its budget.** Explore the [paired runs](benchmarks/retry-admission/), [negative result](benchmarks/retry-pairs/) and [per-worker data](benchmarks/) in the bilingual offline page. This independent lab uses synthetic DSH workloads. Earlier model exercises ran in Pi. The dispatch-code comparison below uses the Zhipu API.

## 台账要求 FIX，为什么验收函数会传回 KILL？

[下载独立 AI 试用回放](https://github.com/VelVet8418/dsh-verdict-lab/raw/refs/heads/main/first-use/index.html) · [查看三种输入与运行方法](first-use/) · [打开验收函数](blind/followup/guard.py) · [查看队列示例](first-use/dispatch.py)

一名没有继承开发对话的 AI 从公开版 v0.2.0 开始，先做盲测，再编写接入代码。14 份合成回执中，6 份建议原样交付、8 份暂缓。有 3 份证据完整，建议却和报告相反。公开函数检查证据与标签格式，试用者的队列还核对了业务含义。打开回放的“接入示例”，更换 L47 的建议，或保存内含原函数和测试脚本的离线示例包。

**One AI developer trial.** An isolated agent tried the published release and implemented a dispatch rule for 14 synthetic receipts. The [walkthrough and reproducible example](first-use/#english) separate evidence checks from the decision to deliver an unchanged proposal. These deliberately chosen cases do not estimate accuracy.

## 两次都建议放行，还要核对吗？

一次工具执行明确失败，智谱 glm-5.3-flash 读到同一份代码和这条输入，两次都建议放行。把 96 条合成输入分成 16 块，块内反序再测。两轮均可判的 90 条中，首轮命中 70 条，反序命中 84 条，分歧 24 条。光查分歧会漏掉那次共同误放。[看逐项结果与分母](first-use/model-check/README.zh-CN.md) · [比较 10 种处置策略](first-use/model-check/POLICY.md#两次判断一致后还要检查什么) · [原代码与清单复测](first-use/model-check/checklist/README.zh-CN.md) · [另看十项开源评测复验](https://github.com/VelVet8418/ai-eval-replays)

**换一批回执复测。** [前一轮](first-use/model-check/batch/README.zh-CN.md)逐条发送答对了 96/96。换成 [108 条新回执](first-use/model-check/transfer/README.zh-CN.md)后，一次发 1、2、6 条分别答对 105、107、90 条。双条与单条只在 4 条上分歧，两者均会漏掉应暂缓的输入。这些都是固定规则下的合成样例。

[On 108 new receipts](first-use/model-check/transfer/) one, two and six per call gave 105, 107 and 90 correct decisions. The one- and two-item runs differed on just four items. Neither reproduced the [earlier single-item result](first-use/model-check/batch/) of 96/96 on a different set.

**Both orders missed one failed tool call.** In a separate [API exercise](first-use/model-check/) the model predicted a supplied function's decisions on 96 synthetic inputs. The two orders disagreed on 24 of 90 jointly valid positions. Compare [ten dispatch policies](first-use/model-check/POLICY.md), read the [checklist comparison](first-use/model-check/checklist/) or explore [ten other evaluation studies](https://github.com/VelVet8418/ai-eval-replays). These results cannot estimate production accuracy.

## 9 对更快，为什么还没达标？

重开一份包含 30,123 条事件的合成会话时，首次读取历史的目标为 250 ms。候选仅对两类带数字序号的重试记录跳过不适用的消息检查。原有行格式、重试顺序和恢复检查都保留。

[![10 对 Linux 首读用时。第 9 对候选慢 24.3 ms，100 个正式进程均超出 250 ms。](benchmarks/history.png)](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.2.0/dsh-benchmarks.html)

在基准页选择 **配对实验 → 重开历史**。每侧用 5 个新进程的中位数计分，原版与候选交替先跑。10 对中 9 对更快，配对节省中位数为 **10.15 ms**，逐对降幅的中位数为 **3.43%**。第 9 对慢了 24.3 ms。原版与候选的 100 个正式样本都超出预算。

[逐对数据与候选补丁](benchmarks/retry-admission/)附 2,377 项差分检查和原测试结果，两个版本各通过 407/407。另一项[仅调整重试索引的实验](benchmarks/retry-pairs/)只有 3/6 对更快。两项独立测量，保留原默认实现。同一台共享主机的结果不足以预测其他负载。

| 还可以查什么 | 结论与证据 |
| --- | --- |
| Windows 的 100 轮为什么超出 7 秒？ | [23 份完成记录](benchmarks/data/host.json)仅执行阶段就用去 12.12–21.86 秒。另有 3 次初始化超时、4 个名额未执行。 |
| 启动与压缩能否一起算？ | [SDK 启动](benchmarks/boot/)与[小帧回放](benchmarks/replay/)使用不同对照。执行时间、存储大小和[回调等待](benchmarks/burst/)需要分开看。 |
| 进程退出 0 就算通过吗？ | [Linux 宿主](benchmarks/linux/)的 111 个工作进程全都正常退出。两轮会话打开测试均因超出时间预算而失败。 |

**欢迎独立复测。** 按[回执说明](benchmarks/peer/)跑一次原版，先在基准页的“本机对照”查看结果。若愿意分享，请只提供自己检查过的 `peer.json`。首次运行和整轮重试都保留，缺样也有价值。请勿发送工作目录、会话或个人配置。

## 两个命令都退出 1。你会保留哪一份报告？

[打开互动页的说明](demo/) · [阅读实测回复](https://github.com/deepseek-ai/deepseek-harness/discussions/16104#discussioncomment-20564401)

[![两张命令回执，两个相同的返回码。先选一张，再揭开报告。](demo/receipts.png)](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.2.0/dsh-verdict-lab.html)

做完盲测，可以试着删掉一条 final，再把“超支一分钱”换成“重叠一分钟”。[270 份等权输入](demo/README.md)中，只看到命令码，即便事后按组猜最常见的预算与时间判定，最多猜中 117 份。加上各状态数量后最多猜中 250 份。这是固定样本上的信息限制，不能用来推断模型准确率。

## 看一眼真实的插件事件

下面的 Trip Card 是可离线安装的 DSH 原生插件，采用独立的 40 元样例。互动页中的命令行练习采用 80 元样例。

同一条 `completed`，够不够让调度器把任务标绿？先看两次真实的工具调用。

| [Trip Card](trip-card/) | DSH 进程 | 工具 | Python | 预算 | 时间 | 交通 |
| --- | ---: | --- | ---: | --- | --- | --- |
| B · 预算 39 元，第一张票 40 元 | 0 | completed | 1 | 违反 | 满足 | 未定 |
| D · 两个活动重叠 15 分钟 | 0 | completed | 1 | 未定 | 违反 | 未定 |

两行都有有效的违反报告，调度器应该分别告诉用户超出预算和时间冲突。这里的 Python 退出码由自定义工具报告。[原始摘要](trip-card/results.json)还记录了一个工具出错、会话仍正常结束的对照。

## 一分钱，一分钟，一个事件

[把两个命令的结果摆到一起](kit/)。TripVerify 的 B 和台账中的 T1-99 都让 Python 退出 1。B 有可用的违规报告，后者没有这个编号。还有一条长结果在 headless 事件里只留下 8,192 字节，模拟服务收到的结果却是完整的。

- [按题复核](kit/README.md) · 两版真实宿主各有 13 份可判读结果、2 份明确无报告的错误、3 份应当暂缓的边界结果。每版另跑 85 项合成变异。
- [独立判读](blind/) · GLM-5.3-Flash 在 Pi Coding Agent 中判读 18 条断言，漏掉一条人为删去 final 的样例。[后续两组题](blind/followup/)各 12/12，[四次限定工具交付](blind/tool-bench/)均通过。题目不同，不能据此推断准确率提升。DSH 只接入本地模拟服务。
- [社区和基准](research/) · 15,870 条公开讨论的标题与元数据。附[49 个进程的时长复核](research/HOST.md)、启动失败记录和验收器放行多余字段的对照。

## 从一次离线验证开始

解压 ZIP，在仓库根目录用 Python 3.12+ 和标准库复算存档、核对[各项基准](benchmarks/)及两个页面的逐字节重建结果。无需安装依赖、启动 DSH、访问账户或调用模型。

```sh
python -I -B -S -X utf8 verify.py --python-only
```

已有 Node 24 时将最后一个选项换为 `--require-node24`，可额外运行六项本机测试。离线核验通过只说明记录与规则一致。实际计时能否达标见各实验。

有 TripVerify 0.3.0 的开发者可以再运行 `python -I -B -X utf8 kit/one_change.py`。它只改第二张票的价格。请回传系统、版本和四行前后差异，无须提供工作目录或会话。

只想看小插件，可以直接用 Node 24 运行下列命令。

```sh
node trip-card/test.mjs
```

这一步重评存档和合成反例。要重跑 DSH，可按[安装和复测步骤](trip-card/README.md)在独立 profile 打包、离线安装、比较安装前后的工具清单。实测版本为 npm `@deepseek-ai/dsh@0.3.0-rc.4`。回环模拟服务预先指定了调用和结束语，Python、工具安装、消息回传和宿主进程实际执行。未测试模型是否会主动选择该工具。

## 可独立复跑的维护案例

| 问题 | 入口 | 当前证据 |
| --- | --- | --- |
| 为什么照发布教程安装会缺参数？ | [双语差异](fixes/publish.patch) · [原版和修订版](fixes/) | `--profile demo` 应放在 `add` 之前。中英文四处不符降至 0。 |
| 一千多元能显示成两个小数点吗？ | [余额补丁](fixes/balance.patch) · [已有反馈 #8178](https://github.com/deepseek-ai/deepseek-harness/discussions/8178) | Node 模拟 6 个默认地区，102 组输入的格式差异从 16 项降至 0。 |
| 放在子项目的 Skill 为什么没出现？ | [12 个发现和调用对照](skills/) | 逐项核对首个请求里的简介、手动注入的正文和工具实际返回。无 Git 对照需把脚本复制到 Git 工作树外。 |
| JSON 能解析就能相信字段吗？ | [Windows 实验](windows-text/) | 同一条输出中，ASCII 和数字正确，中文和票券符号失真。两行诊断也保留在记录里。 |

依据 [DSH 9e7a095](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b)。这是非官方的复现实验与候选补丁。[教程勘误已提交讨论](https://github.com/deepseek-ai/deepseek-harness/discussions/16152)。本项目不代表 DeepSeek 或任何官方合作。欢迎提供同一输入的不同结果，请附系统、版本、实际差异和最短复跑步骤，不要发送个人会话、密钥或完整工作目录。

## 许可

本项目新写的程序、说明与合成示例采用 [MIT](LICENSE)。DSH 源码及补丁中的上游内容遵循 [DeepSeek MIT](fixes/LICENSE.upstream)。[上游模拟服务](kit/vendor/LICENSE)和[社区日志题及相关补丁](blind/LICENSE-Bit0620.txt)各自保留原许可声明。基准节选和改动的归属见[解析器](benchmarks/resolver/NOTICE)、[压缩器](benchmarks/frames/NOTICE)和[回放](benchmarks/replay/NOTICE)。TripVerify、cite-or-die、Node、Python 等由用户另行准备。
