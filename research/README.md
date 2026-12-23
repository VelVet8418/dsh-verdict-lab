# 社区问题与复测边界

本页为非官方的社区观察和局部基准，2026-12-20。上游快照 [9e7a095](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b)。

12 月 20 日至 23 日的[跨平台基准](../benchmarks/)保留首轮结果，另列启动、压缩和重开历史的独立对照。要与本机比较，可导出一份[脱敏回执](../benchmarks/peer/)。

## 公开讨论

[汇总](discussions.json)的最后一项创建时间锚点为 [#16150](https://github.com/deepseek-ai/deepseek-harness/discussions/16150)。使用 GitHub 的公开 GraphQL Discussions 连接，按创建时间升序依次读 159 页，每页最多 100 条，按编号去重。读取时各页报告的总数都是 15,870，汇总也得到 15,870 个不同编号。每页以当时的标题和状态为准，期间仍可能编辑或移动。仅重点阅读了相关正文和回复，不发布全量列表或个人信息。标题没命中不能排除已有反馈。零评论、未采纳和未解决是三个不同概念。

- [#5551](https://github.com/deepseek-ai/deepseek-harness/discussions/5551)涉及同一文档的链接。[双语勘误 #16152](https://github.com/deepseek-ai/deepseek-harness/discussions/16152)修订的是安装选项与包名，这是后续反馈，未计入采集。
- [#16104](https://github.com/deepseek-ai/deepseek-harness/discussions/16104)、[#4410](https://github.com/deepseek-ai/deepseek-harness/discussions/4410)、[#4988](https://github.com/deepseek-ai/deepseek-harness/discussions/4988)已有命令结果与完成状态的讨论。[本次实测回复](https://github.com/deepseek-ai/deepseek-harness/discussions/16104#discussioncomment-20564401)提供[可运行的正常功能对照](../kit/)。
- [#841](https://github.com/deepseek-ai/deepseek-harness/discussions/841)、[#16131](https://github.com/deepseek-ai/deepseek-harness/discussions/16131)和 [#12050](https://github.com/deepseek-ai/deepseek-harness/discussions/12050)都涉及项目根选择。只选当前目录和逐层合并是不同诉求。[12 例](../skills/)用异名技能排除遮蔽，再单独测同名。
- 余额显示 [#8178](https://github.com/deepseek-ai/deepseek-harness/discussions/8178)、Windows 输出 [#4924](https://github.com/deepseek-ai/deepseek-harness/discussions/4924)、[#4777](https://github.com/deepseek-ai/deepseek-harness/discussions/4777) 都已有报告。这里补充了西班牙地区五位分组和 JSON 可解析但字段改变的边界。

## 基准要看分母

**社区题库。** 见 [dsh-benchmark / dsh-regress 的本地记录](community-bmk.json)。starter、long、hard 共 15 题，62 项检查。空白工作区通过 33 项检查，却没有整题通过。合成参考交付的一轮完整运行通过 14 题，61 项检查。唯一未过的 plugin-mcp-bridge 原始限时为 150 ms，另做单题复检通过 2/3，不能拼成单轮满分。未评测 15 题的模型解题率。

[Windows 测试启动差异](win-cmd.patch)使同一中文带空格路径下的社区自测从 5/7 到 7/7。[日志题补丁](log-keys.patch)只加一个根对象检查，能拒绝多余字段。对同一题分别有预设的 DSH 写盘对照、[Pi 编程模型工具实测](../blind/)与人为加键反例。原仓 [8dcda44](https://github.com/bit0620/dsh-benchmark/tree/8dcda44fa2056d8dfa838251b8716a896ace2f55) 及 [ccfbedb](https://github.com/bit0620/dsh-regress/tree/ccfbedb944d480e51342b368ac62eff32146fe44) 保留各自 [MIT 许可](LICENSE-Bit0620.txt)。

**上游基准。** Windows 本机单独运行 [session-open 文件](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/benchmarks/session-open)。[两轮共 84 个 worker 正常退出](session-open.json)，但每轮 19 个测试中 7 个未达预算。旧 V0 会话首次打开并迁移，中位数分别为 2890.1 和 844.6 ms，上游预算 550 ms。两轮是同一版本，首轮可用内存仅 582 MiB。机器负载和缓存未控制，没有证据表明版本退化。12 次 V8 老生代 128 MiB 限制检查完成，该限制不等于进程总内存上限。

[首次请求](first-request.json)曾有两次预试超时和一次正式文件初始化中断。保留失败记录后另行串行测量，得到五进程首次额外耗时中位数 **113.03 ms**，符合 250 ms 预算。长会话的 sdk-minimal 每个样本读文件 800 次，两轮总耗时中位数 19.40 和 20.30 秒，均超过 7 秒预算。详见[逐样本复算、失败和复跑说明](HOST.md)。尚无本机上游全套基准结果。

## 维护约定

先尽量复用固定输入和预期，不修改原始时间限制。新版本只开新记录，先看变化在哪一层。遇到已修复或有等价复现的情况，标上版本和链接就停止重复投稿。
