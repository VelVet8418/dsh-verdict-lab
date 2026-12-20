# DSH Verdict Lab

**非官方 DeepSeek Harness 社区项目 · Windows 实测 · AI 辅助开发与复核**

同一条 `completed`，够不够让调度器把任务标绿？先看两次真实的工具调用。

| [Trip Card](trip-card/) | DSH 进程 | 工具 | Python | 预算 | 时间 | 交通 |
| --- | ---: | --- | ---: | --- | --- | --- |
| B · 预算 39 元，第一张票 40 元 | 0 | completed | 1 | 违反 | 满足 | 未定 |
| D · 两个活动重叠 15 分钟 | 0 | completed | 1 | 未定 | 违反 | 未定 |

两行都有有效的违反报告，调度器应该分别告诉用户超出预算和时间冲突。这里的 Python 退出码由自定义工具报告。[原始摘要](trip-card/results.json)还记录了一个工具出错、会话仍正常结束的对照。

## 从一次离线验证开始

下载源码后，在根目录使用 Node 24 运行。无需凭据或联网。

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

依据 [DSH 9e7a095](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b)。这些是独立复现实验与本地候选补丁，维护者尚未确认或合并。本项目不代表 DeepSeek 或任何官方合作。欢迎提供同一输入的不同结果，请附系统、版本、实际差异和最短复跑步骤，不要发送个人会话、密钥或完整工作目录。

## 许可

本项目新写的程序、说明与合成示例采用 [MIT](LICENSE)。DSH 源码及补丁中的上游内容遵循 [DeepSeek MIT](fixes/LICENSE.upstream)。TripVerify、Node、Python 等由用户另行安装，各自保留原许可。
