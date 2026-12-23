# 100 轮工具调用 · Paired SDK replay

**实验候选，保留异步默认值。** 两侧都加载同一份[目录解析候选](../resolver/)。唯一比较项是[小帧压缩](../frames/)。输入不超过 8,192 个 UTF-8 字节时，候选在主线程同步压缩，更大的帧仍走异步路径。两侧都保留 Zstandard 校验和、写盘和同步检查点。不能用这组实验判定启动提速。

**Keep the default.** Both sides share a resolver change. Only small-frame compression differs. The experiment measures 100 turns after startup. These are separate machines, with uncontrolled load and caches. Do not pool them, infer an OS effect or substitute these results for scored runs.

[测前方案 · Protocol](plan.md) · [逐对数据 · Every slot](../data/paired.json) · [复算 · Verifier](../check_paired.py) · [来源 · NOTICE](NOTICE)

## 2026-12-22 · Results

| Host | Complete pairs | Faster, original first | Faster, candidate first | Median turns saved | Median total saved | Stored bytes, after − before |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows x64 | 6/8 | 2/3 | 3/3 | 1,940.14 ms · 12.15% | 7.57% | +655 |
| Linux x64 | 8/8 | 4/4 | 4/4 | 120.70 ms · 4.83% | 4.56% | +3,611.5 |

每台机器独立串行跑 8 对，奇数对原版先跑，偶数对候选先跑。双方都成功才成对，至少 6 对才汇总。逐对计算耗时差和相对降幅，再分别取中位数。总用时包含启动与关闭。Windows 第 1 对执行反而慢约 155 ms，14 个完整进程总计时均超过 7 秒。失败样本不补值，未配对成功样本仍保留。

Each worker reads one 2,048-character synthetic file eight times per turn with a local scripted provider. Validation after close checks a contiguous decoded log with 2,706 lines including the header, 800 calls, 800 results containing the numbered text, 200 assistant messages and 100 turn ends. Only complete pairs count. With at least six, take the median of each pair's `100 × (before − after) / before`. Total includes launch and shutdown. Compressed bytes can change.

| 阶段 · Stage | Windows | Linux |
| --- | --- | --- |
| 预试 · Excluded pilots | 1. 初始化超时 / 传输失败 · init timeout / transport failure. 2. 两次初始化超时 · two init timeouts. 3. 均完成 · both complete | 两组均完成 · both pairs complete |
| 对照 · Comparison | 原版第 5 对场景超时，第 8 对初始化超时 · before timed out in profile 5 and initialization 8 | 16/16 complete |
| 独立跟踪 · Separate trace | 5 次初始化超时，1 次外层超时，2 次未执行 · 5 init timeouts, 1 worker timeout, 2 unattempted | 8/8 complete |

Windows 无可用跟踪。Linux 每份跟踪的 1,203 帧全部符合小帧条件，1,201 次追加中有 800 批以工具调用结束。后者每进程累计编码耗时的中位数为 230.15 → 82.54 ms。计时含调度，不能从未插桩对照里直接扣除。

No Windows trace completed. Linux traces cover encoding, open, stat, write, sync and close. These wall intervals include scheduling. Larger inputs and interactive workloads need independent tests.

### 32 路并发的代价 · Callback delay at 32 concurrent frames

| Host | Burst wall median, ms | Immediate callback median, ms | Callback p95, ms |
| --- | ---: | ---: | ---: |
| Windows | 16.064 → 1.629 | 1.641 → 1.858 | 7.829 → 4.783 |
| Linux | 13.068 → 0.749 | 0.446 → 0.759 | 0.922 → 1.359 |

整批压缩更快，两台机器的回调等待中位数都变长，Linux 尾延迟也上升。同步压缩可阻塞同一事件循环，不能据此改默认值。此处只测编码器。[另一次三方案实验](../burst/)独立计数。

Each process measures 41 bursts after five warmups with four libuv workers. Values are medians of six process statistics per side, including nearest-rank p95. Both median callback delays increased. This scheduling probe omits disk I/O and cannot predict interactive latency.

## 离线复算 · Offline verification

仓库根目录，Python 3.10+。第二条另需 Node 24。无需安装 DSH 或联网。From the repository root, verify the archive and 16 rejection cases, then optionally check mixed frames.

```sh
python -I -B -S -X utf8 benchmarks/check_paired.py
node benchmarks/frames/check.mjs
```

## 独立重跑 · New run

使用 Node **24.22.3**、短路径、干净可写的个人测试目录和 LF 源文件。按主机分别执行，Linux 可将 `python` 换为 `python3`。下例从仓库根目录开始，新建临时目录，只有 npm 安装需要网络。不要用日常配置或密钥。若 Windows 主目录超过 105 字符，换更短的路径。

Use a fresh checkout on each host. The npm step fetches public dependencies. Direct build hashes are checked, transitive dependencies may differ. The runner uses a temporary CLI, a process-local loader and a private home per worker. Installed files stay intact. No API key or external model is required.

```sh
mkdir trial-local
cd trial-local
mkdir runtime
npm install --prefix runtime --ignore-scripts --no-audit --no-fund --save-exact @deepseek-ai/dsh@0.3.0-rc.4 @deepseek-ai/dsh-sdk-client@0.3.0-rc.4
node ../benchmarks/replay/run.mjs pilot runtime/node_modules
```

记录每次打印的 `trial-*` 路径。先排查失败，保留所有预试，最后一对预试两侧完整后才继续。比较过程中不补跑单边。初始化和请求各限 15 秒，40 秒请求关闭，外层上限 60 秒。非完整运行可退出 1，先查看私有日志，不能忽略进程异常。

Keep every printed trial path. The exporter requires a final pilot pair with both sides complete. Investigate failures before proceeding. Preserve unsuccessful slots and never refill them. Run each command separately. Keep raw directories private.

```sh
node ../benchmarks/replay/run.mjs compare runtime/node_modules
node ../benchmarks/replay/run.mjs trace runtime/node_modules
node ../benchmarks/replay/latency.mjs lag.json
```

将示例目录换成实际路径，按顺序重复 `--pilot` 纳入早期试跑。Replace the example paths, repeat `--pilot` in execution order and use a new output filename. Inspect the reduced receipt before sharing.

```sh
python -I -B -S -X utf8 ../benchmarks/check_paired.py --pilot trial-P/results.json --compare trial-C/results.json --trace trial-T/results.json --lag lag.json --out receipt.json
python -I -B -S -X utf8 ../benchmarks/check_paired.py --check receipt.json
```

AI 辅助的非官方复现。Independent AI-assisted experiment. [DeepSeek MIT](LICENSE.upstream) · [Community MIT](../../LICENSE)
