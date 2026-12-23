# Retry index paired replay · 重试索引配对复测

**No consistent first-history improvement in this run.** The candidate was faster in three of six pairs. Both versions exceeded 250 ms in all six measured invocations per side. The paired median was −0.05 ms. That half-step comes from averaging the two central differences, −1.8 and +1.7 ms, after upstream rounding to 0.1 ms.

**这次实验没有观察到稳定的端到端收益。** 候选三次更快、三次更慢，两边各六轮均超过 250 毫秒预算。配对差值中位数 −0.05 毫秒来自中间两项 −1.8 与 +1.7 的平均值。上游计分精度为 0.1 毫秒。

[Plan recorded locally before the pilot](plan.md) · [All samples](results.json) · [Candidate and correctness checks](../retry-index/README.md) · [Separate Linux suite results](../linux/README.md)

| Pair | Order | A original (ms) | B candidate (ms) | B − A (ms) |
| --- | --- | ---: | ---: | ---: |
| Excluded pilot | AB | 311.2 | 311.5 | +0.3 |
| 1 | AB | 321.6 | 296.0 | −25.6 |
| 2 | BA | 292.7 | 315.1 | +22.4 |
| 3 | AB | 293.1 | 309.6 | +16.5 |
| 4 | BA | 312.1 | 313.8 | +1.7 |
| 5 | AB | 296.4 | 294.6 | −1.8 |
| 6 | BA | 296.9 | 293.8 | −3.1 |

## What ran · 复测范围

December 22, 2026, Linux x64, Node v24.22.3, two logical CPUs, npm 0.3.0-rc.4. The [original case](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/benchmarks/session-open/session-open.bench.ts#L534-L567) opens a synthetic current-generation log and waits for the first Host history snapshot. It includes 20 turns × 500 failed attempts, 20,000 retry events and 30,123 total events in 20,041 compressed frames.

Each letter is one filtered Vitest invocation with five fresh workers. The runner disables file retries for this experiment. Both arms preload the same [hook](hook.mjs), which reads both module versions and selects one in memory. It records the entry hash and verifies one load per worker. Each invocation hashes the compressed fixture after sampling. Each worker hashes the JSON serialization of the snapshot records after timing and final GC. All 70 worker exits were zero. The input hashes and record hashes matched across all attempts. All 14 filtered invocations exited 1 on the original budget assertion. The replay script exits separately from those assertions.

Each pair contributes one difference between medians. Ten pilot workers are excluded from the 60 measured workers. This small experiment covers one workload with uncontrolled machine load and caches. It cannot establish equivalence or isolate how much time the validator itself saved.

每个字母为一次定向测试，由五个新进程给出中位数。两边加载同一个钩子，只在内存中选择不同的模块版本。70 个进程均正常退出，压缩输入及快照记录各自的指纹一致。14 次定向测试均因上游预算断言退出 1。预试十个进程单独保留，正式六对共六十个进程。机器负载和缓存未受控，不能据此证明两版本等效或推断校验器本身节省了多少时间。

## Reproduce · 复现

Use an LF checkout to preserve the recorded hashes. From this directory, verify all recorded samples and 14 negative controls offline with Python 3.10+.

```sh
python3 -I -B -S -X utf8 check.py
```

For new measurements, follow [Linux setup](../linux/README.md) in a fresh scratch directory through the `--check` command. Skip the three-suite invocation. Keep the same shell, with `lab` pointing to the Linux directory and `CPUS` set to two allowed logical CPUs.

新实验请在临时目录按 Linux 文档准备依赖，到 `--check` 为止。继续在同一终端运行下列命令。新数据留在临时目录，原始日志可能包含机器信息。

```sh
pairs="$lab/../retry-pairs"
taskset -c "$CPUS" nice -n 10 python3 -I -B -S -X utf8 "$pairs/run.py" "$lab/../retry-index/runtime.patch"
python3 -I -B -S -X utf8 "$pairs/check.py" results.json
```

The second check allows different timings but requires the same fixture and record digests. A failed pilot stops the replay. An incomplete measured arm retains a null score and its private logs. The verifier requires a complete design and rejects such captures. No missing sample is replaced. The plan file predates the local pilot and has no independent public timestamp.

Independent AI-assisted experiment. / AI 辅助的独立实验。
