# DSH 基准与验收 · Benchmarks & grading

[下载单文件 HTML](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.2.0/dsh-benchmarks.html) · [全部发布附件](https://github.com/VelVet8418/dsh-verdict-lab/releases/tag/v0.2.0) · [返回项目](../README.md)

解压源码后双击本目录的 [index.html](index.html)。页面内置数据，可切换中英文、用键盘浏览逐轮记录、导出公开数据。导入的回执只用于本页对照，不写入导出文件。图表无需联网，主动点击外部来源会打开 GitHub。

**One file, six views.** Save the HTML and open it locally. Choose **English**, then **Paired tests → Reopen history** to inspect every pair. The original and candidate each missed 250 ms in 50 of 50 measured workers. The candidate was faster in 9 of 10 pairs. Independent AI-assisted work on a fixed [upstream snapshot](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b) and npm 0.3.0-rc.4. Keep the released defaults.

## 从哪一页看起

| 页面 | 可以查到什么 | 原始记录和方法 |
| --- | --- | --- |
| 计时结果 | 首次请求、长会话、会话打开。可切换平台和轮次，分辨初始化失败、缺样和超时长预算。 | [Windows](data/host.json) · [首轮方法](../research/HOST.md) · [Windows 会话打开](../research/session-open.json) · [Linux](linux/) |
| 启动对照 | CLI 内部的目录解析调用从 1,294 降到 648。Windows 两配置分别只有 3/6、0/6 对完整，无法汇总整段启动。Linux 各 6/8 对更快。 | [解析候选](resolver/) · [回归矩阵](matrix/) · [Linux SDK 启动](boot/) |
| 配对实验 → 小帧压缩 | 100 轮执行阶段的配对降幅中位数为 Windows 12.15%、Linux 4.83%。两侧都用了同一目录解析候选，另列文件大小与回调等待。 | [两平台回放](replay/) · [逐对数值](data/paired.json) · [编码与恢复](frames/) · [并发代价](burst/) |
| 配对实验 → 重开历史 | 重试索引仅 3/6 对更快。另一个候选简化行检查，9/10 对更快，第 9 对慢了 24.3 ms。两次各有独立原版对照。 | [索引](retry-index/) · [六对](retry-pairs/) · [行检查与十对](retry-admission/) |
| 逐轮追踪 | Windows 5 个进程的 500 轮工具调用，4,000 次文件读取。可逐轮查看。两次调用间的时间不能直接归给磁盘或模型。 | [追踪数据](data/diagnostics.json) · [复算](check_diagnostics.py) |
| 验收题 | 15 道社区练习按整题或 62 个检查项计分。另列 Pi 的漏判、纯文本交付失败、两组判读及四次限定工具交付。 | [社区对照](../research/community-bmk.json) · [首轮](../blind/) · [判读](../blind/followup/) · [工具](../blind/tool-bench/) |
| 本机对照 | 选择 Windows 或 Linux x64 存档，导入另一台机器的 `peer.json` 对照同一平台的五项计时。 | [导出说明](peer/) · [导出脚本](peer/receipt.py) · [格式测试](peer/test_receipt.py) |

## 一条命令离线复核

解压后在**仓库根目录**使用 Python 3.12+ 标准库。脚本逐项重算存档，核对两个 HTML 的字节，不运行宿主、调用账号或测量新速度。

```sh
python -I -B -S -X utf8 verify.py --python-only
```

- 已有 Node 24 时，用 `--require-node24` 替换 `--python-only`，加测六项本机行为。实测 Node 24.22.3。无参数时按本机可用版本选择。
- 只看历史首次读取可运行 `python -I -B -S -X utf8 benchmarks/retry-admission/check.py`。它检查预试、顺序、快照摘要、进程和套件退出码、配对统计及 14 处人为矛盾。407 项原测试只复核存档，重新运行见[实验说明](retry-admission/)。
- 修改图表后用 `python -I -B -S -X utf8 benchmarks/build.py` 重新生成页面。追加 `--check` 只比较。已装 Python Playwright 及三种浏览器时，可以运行 `python -I -B -X utf8 benchmarks/test_ui.py --width 1280 390 320 288`。

| 离线检查入口 | 覆盖范围 |
| --- | --- |
| [check_host.py](check_host.py) · [linux/check.py](linux/check.py) | 原时间预算、逐次重试、进程名额、社区计分分母 |
| [check_diagnostics.py](check_diagnostics.py) · [boot/check.py](boot/check.py) · [matrix/check.py](matrix/check.py) | 阶段追踪、启动配对、原测试和新增调用次数回归的摘要 |
| [check_assets.py](check_assets.py) · [check_paired.py](check_paired.py) · [burst/check.py](burst/check.py) | 压缩与回放文件摘要、配对和缺样、并发统计 |
| [retry-pairs/check.py](retry-pairs/check.py) · [retry-admission/check.py](retry-admission/check.py) | 两次独立的首次历史读取对照 |
| [offline_checks.py](../blind/offline_checks.py) · [followup/check.py](../blind/followup/check.py) · [tool-bench/check.py](../blind/tool-bench/check.py) | 首轮错误、证据不足时的暂缓规则、四份文件交付 |

## 怎么复测和解释

1. 要测原版，请按 [Windows](../research/HOST.md) 或 [Linux](linux/) 在独立目录准备依赖。DSH 使用合成会话、本地适配器或回环服务。真实模型只在 Pi 编程练习使用。社区题的参考交付与模型练习分别计分。
2. 先看工作量和有效样本，再读计分。首次请求指标在每个进程内用首次时长减随后三次时长的中位数。100 轮原测试的 7 秒包含启动、执行与关闭。Windows 有 23 份完成记录，仅执行阶段最短就要 12.12 秒。Linux 同项一次完整计分约 2.93 秒。两台机器的负载、缓存和硬件各异，无法据此推断系统差异。
3. 诊断和候选实验另列。按各自测前方案交替先后次序，先算逐对差值或降幅再取中位数。启动图显示原版减候选，重开历史显示候选减原版。未配对的成功样本也保留，但不进入配对统计。不要把不同候选的节省相加。
4. 如愿意提供独立对照，分享前只检查并保留[导出的回执](peer/)。原始目录可能包含本机信息。回执只覆盖原版的五项计时，无法替代历史首读候选的独立复测。

[原创部分 MIT](../LICENSE) · [上游许可](frames/LICENSE.upstream) · [解析器归属](resolver/NOTICE) · [压缩器归属](frames/NOTICE) · [回放归属](replay/NOTICE) · [社区练习许可](../blind/LICENSE-Bit0620.txt)
