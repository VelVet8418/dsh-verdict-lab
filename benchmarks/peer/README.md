# 导出 Windows 或 Linux x64 主机的计时回执

Windows 请按[宿主复跑说明](../../research/HOST.md)运行原版 [run-host.mjs](../../research/run-host.mjs)。Linux x64 请按 [Linux 复跑说明](../linux/README.md)使用 [linux.patch](../linux/linux.patch) 调整环境。选择 `first-request agent-continuation`，也可只选其中一个。等跑分器退出后，在本仓库根目录执行下列命令。把 `run-ABC123` 换成存有 `results.json` 的目录路径。支持带空格的路径，也支持跑分器退出 1 的情况。

```powershell
python -I -B -X utf8 benchmarks/peer/receipt.py "run-ABC123" -o peer.json
```

只需 Python 3.10+ 标准库。工具只读取本机文件，不联网、不启动 DSH。省略 `-o peer.json` 可以先查看输出。指定文件须尚不存在。退出 0 表示导出成功，每项是否达标请查看回执。退出 2 表示输入不支持、证据矛盾或写入失败。分享前检查生成的 JSON，仅分享这一个文件。安装路径、端口、账号、CPU 型号、时间戳和原始日志均不会导出。

- 回执保留版本、平台、架构和逐轮数字。首次请求按每个进程的首次耗时减随后三次中位数计算，允许负值。其他四项使用各自的总耗时。每项需五个有效样本，并与工作量、输出摘要及跑分器记录一致，才用中位数对照预算。等于预算算 `OK`，大于算 `OVER`。
- `failedSample` 是失败的工作进程序号，从 1 开始。`unattempted` 列出明细中没有继续执行的名额。整个明细文件缺失时，该轮五个名额都记为 `unknown`。缺样、缺摘要或缺计分记录均为 `MISSING`，中位数留空。首轮和整文件重试分别保存。失败原因需另查本机日志。
- 仅核对这一版跑分器的五个时间指标。测试套件还可能因内存或其他断言失败。只读取 `results.json` 已登记的轮次，损坏或缺失的清单不提供可信的版本依据。回执不能证明输入文件未经修改，也不能单独证明跨机器性能变化。

在离线对比页打开 `peer.json`，页面会按回执平台切换到对应存档，分别记住选择的日期。Windows 示例可比较不同日期。Linux 仅有 12 月 22 日一份存档，点“查看 Linux 存档”可单独浏览，导入自己的 Linux 回执后才出现对照值。同一平台的硬件和负载仍可能不同。

Linux 清单可以同时登记独立的 `session-open` 及其重试。工具只检查其轮次顺序和退出信息，跳过明细、分数及导出。仅含 `session-open` 的目录无法生成计时回执。五项计时达标也不能代表整个 Linux 跑分通过。

## Share a Windows or Linux x64 timing receipt

Run the [unmodified Windows host runner](../../research/HOST.md) or the [patched Linux x64 runner](../linux/README.md) with `first-request agent-continuation` or either suite alone. After it exits, use the command above from this repository, replacing `run-ABC123` with the directory containing `results.json`. The exporter uses only the Python 3.10+ standard library. Omit `-o` to preview. Review and share only the new JSON file. Nothing is uploaded.

The `dsh-peer-v1` format covers DSH `9e7a095`, release `0.3.0-rc.4`, Node 24, Windows (x64, arm64, ia32) and Linux x64. The viewer selects an archive for the same platform automatically. Hardware and load may still differ. Linux manifests may include `session-open` attempts. Only their order and exit information are checked. Their detail files stay unopened, and they cannot produce a receipt on their own.

A receipt records each supported attempt separately. Each first-request sample is the first wait minus the median of the next three. Other samples are elapsed totals. A median requires all five samples plus matching payload and score. Missing evidence yields `MISSING`. A failed worker has a one-based `failedSample`. Later slots absent from an intact log are `unattempted`. A missing detail file leaves all slots `unknown`. The suite exit is 0 or 1, or null for abnormal termination. Do not infer a timeout from a missing sample.

Exporter exit 0 means a receipt was generated, even for a failed suite. Exit 2 means an unsupported or inconsistent capture or a file error. Only the five elapsed-time metrics are checked. No heap verdict, error text, timestamp, host name or path is exported. This is a consistency check on local files, with no authentication of their origin.

Run the offline fixture tests with `python -I -B -X utf8 benchmarks/peer/test_receipt.py`. The tests reconstruct Linux worker reports from [public samples](../linux/host.json) and use unreadable session details to check that these files are skipped. No private captures are required. Either supported capture can be exported on another platform.
