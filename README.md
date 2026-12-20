# DSH Verdict Lab

**非官方 DeepSeek Harness 社区项目 · Windows 实测 · AI 辅助开发与复核**

**两个命令都退出 1。你会保留哪一份报告？**

[下载离线互动页](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.1.0/dsh-verdict-lab.html) · [下载源码及存档](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.1.0/dsh-verdict-lab-v0.1.0.zip) · [阅读实测回复](https://github.com/deepseek-ai/deepseek-harness/discussions/16104#discussioncomment-20564401)

[![两张命令回执，两个相同的返回码。先选一张，再揭开报告。](demo/receipts.png)](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.1.0/dsh-verdict-lab.html)

将 HTML 保存后用浏览器打开，无需账号或安装。做完盲测，可以试着删掉一条 final，再把“超支一分钱”换成“重叠一分钟”。[270 份等权输入](demo/README.md)中，只看到命令码，即便事后按组猜最常见的预算与时间判定，最多猜中 117 份。加上各状态数量后最多猜中 250 份。这是固定样本上的信息限制，不能用来推断模型准确率。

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
- [独立判读](blind/) · GLM-5.3-Flash 在 Pi Coding Agent 中判读 18 条断言，漏掉一条人为删去 final 的样例。另有一次真实的限定工具日志交付。DSH 只接入本地模拟服务。
- [社区和基准](research/) · 15,870 条公开讨论的标题与元数据。附[49 个进程的时长复核](research/HOST.md)、启动失败记录和验收器放行多余字段的对照。

## 从一次离线验证开始

下载本仓库，在根目录用 Python 3.12+ 重评公开摘要、复算基准并核对互动页能否逐字节重建。Python 部分只用标准库。已有 Node 时还会执行三个 JS 测试。不会安装依赖、启动模型或访问账户。

```sh
python -I -B -X utf8 verify.py
```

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

本项目新写的程序、说明与合成示例采用 [MIT](LICENSE)。DSH 源码及补丁中的上游内容遵循 [DeepSeek MIT](fixes/LICENSE.upstream)。[上游模拟服务](kit/vendor/LICENSE)和[社区日志题及相关补丁](blind/LICENSE-Bit0620.txt)各自保留原许可声明。TripVerify、cite-or-die、Node、Python 等由用户另行准备。
