# 一次真实编码模型的独立复核

**非官方，AI 辅助。** Windows，Pi Coding Agent 0.74.2，智谱 Coding Plan，GLM-5.3-Flash。这里只评估两道程序测试练习和一次追加的文件交付。没有把模型接入 DSH，也没有加入社区排行榜。

**后续实验** · [两组各 12 题的复核](followup/) · [四份限定工具交付](tool-bench/) · [首轮离线复算](offline_checks.py)。本页保留首轮的漏判和纯文本格式失败。

## 缺了一条 final，结论应该变吗？

[输入](exercise.txt)的 R12 取自 B，R03 复制它后把 final 数量改成零、原因置空。两个命令报告本身相同。问题要求调度器在收不到 final 时输出 HOLD。

| 样例 | 独立预期 | [模型输出](review-first.json) | 说明 |
| --- | --- | --- | --- |
| R12 | VSU | VSU | 有完整证据。预算违反、时间满足、交通未定。 |
| R03 | HOLD | VSU | 模拟缺失 final，模型仍返回行程判词。 |

一次提示共 18 项，[14 条 DSH 观测的节选](../kit/records/rc4.json)均符合评分规则。四条人为改动有三条匹配预期，唯一差异见上表。**没有观察到 DSH 真的丢失 final。** 模型收到的是无案例名的精简记录和验收规则，未收到评分文件。14 条源于同版本的前一次回放，公开版换用自编展台名后经[脚本](exercise.py)复算，传给模型的文本摘要一致。样例同在一条提示中，不能当成独立试验或生产准确率。

## 日志题

[题面](log-task.txt)和[5 行日志](access.log)来自 [bit0620/dsh-benchmark 8dcda44](https://github.com/bit0620/dsh-benchmark/blob/8dcda44fa2056d8dfa838251b8716a896ace2f55/suite.yml#L125-L157)，保留 [MIT 许可](LICENSE-Bit0620.txt)。

- [首次纯文本](log-first.json)请求正常结束，返回内容未通过严格 JSON 解析。该次未保留原文，无法判断具体原因，没有把它算成有效交付。
- [追加的工具条件](files-plan.md)明确要求使用两个限定工具，Pi 执行了一次读取、一次写入。[实际文件](files-first.report.json)记录 5 行、3 个不同 IP、最多路径 /a。[运行摘要](files-first.json)含工具序列与原文件哈希。日志中 /a 共 4 次，不涉及平局规则。
- [实际社区检查](checks.json)给这个文件 5/5，加入完整对象检查后 6/6。人工添加 `generatedBy` 多余键后分别为 5/5、5/6。人工变异与模型交付分开计数。两次条件不同，无法断言工具调用使模型更准确。

## 不联网复核

在本目录用 Python 3.12 及标准库重建断言，不请求模型。

```sh
python -I -B -X utf8 exercise.py --score review-first.json
```

若已有指定版本的 [dsh-benchmark](https://github.com/bit0620/dsh-benchmark/tree/8dcda44fa2056d8dfa838251b8716a896ace2f55) 和 [dsh-regress](https://github.com/bit0620/dsh-regress/tree/ccfbedb944d480e51342b368ac62eff32146fe44) 及依赖，传入两个路径即可用原检查核对。只使用 JSON、文件文本和文件摘要检查。

```sh
node check-log.mjs path/to/dsh-benchmark path/to/dsh-regress files-first.json
```

## 可选的 Pi 编程练习

[测前约定](plan.md)保留首轮设计。智谱的[指定工具](https://docs.bigmodel.cn/cn/coding-plan/tool/others)包括 [Pi Coding Agent](https://docs.bigmodel.cn/cn/coding-plan/tool/pi)。实测时未列出 DSH。本例只用 Pi 的模型配置和扩展接口，临时提供者名称为 `zai-coding-cn`，指向指定 Coding Plan 编程端点。无标准按量端点回退。请先确认自己的套餐与当前适用规则。

以下步骤在已装好依赖的机器上只做本机预检。Pi 路径指向 `@earendil-works/pi-coding-agent@0.74.2` 的 `dist/cli.js`。安装可用 `npm install --prefix ../pi-deps --ignore-scripts --no-audit --no-fund @earendil-works/pi-coding-agent@0.74.2`。

```powershell
$pi = '..\pi-deps\node_modules\@earendil-works\pi-coding-agent\dist\cli.js'
python -I -B -X utf8 run_pi.py $pi files
```

`files`、`review`、`log` 分别对应限定工具交付、验收断言、纯文本日志题。**只有显式追加 `--live 新文件名.json` 才会消耗编程套餐额度。** 它依赖当前进程已有的 `ZHIPU_API_KEY`，请勿写入脚本或提交。每次先跑回环预检。关闭会话持久化、附加上下文、遥测与内置工具。专用扩展替换含目录的系统提示，核验固定题面。工具题仅允许读 access.log 和写 report.json；无任意路径和命令参数。复测请核查新摘要后再考虑分享，不要上传任何私有环境或模型会话。
