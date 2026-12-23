# SDK launch to initialization on Linux · Linux SDK 启动至初始化完成

On one Linux x64 machine, the resolver candidate started faster in six of eight pairs for each profile. The median paired savings were **24.36 ms for sdk** and **12.09 ms for sdk-minimal**. Both profiles also had two slower launches. The order split was larger for sdk-minimal. Arm order and profile order changed together, so the split cannot isolate either effect. This small, single-machine result leaves the Windows evidence unchanged.

同一台 Linux 机器上，两种配置各有八对完整观测，候选各有六对启动较快、两对较慢。原版减候选的配对差中位数分别为 **24.36 毫秒**和 **12.09 毫秒**。两版次序和配置次序同时变化，无法单独判断哪项影响了差值。Linux 结果不能补齐 Windows 缺样。

[Local pre-run plan](plan.md) · [All 36 workers](results.json) · [Resolver change](../resolver/reuse-real-dir.patch) · [Correctness matrix](../matrix/README.md) · [Upstream notice](../resolver/NOTICE)

| Profile | Complete pairs | A − B median | AB median | BA median | B faster |
| --- | ---: | ---: | ---: | ---: | ---: |
| sdk | 8/8 | +24.362 ms | +22.947 ms | +24.362 ms | 6/8 |
| sdk-minimal | 8/8 | +12.085 ms | +5.175 ms | +15.081 ms | 6/8 |

A is released npm app-boot 0.3.0-rc.4. B replaces only `prefixes` and `compileResolution`. A positive number means less time with B. Values below are within-pair differences in milliseconds, rounded for display.

| Pair | Order | sdk | sdk-minimal |
| --- | --- | ---: | ---: |
| 1 | AB | +73.192 | −1.181 |
| 2 | BA | +28.940 | +17.523 |
| 3 | AB | +13.435 | −21.077 |
| 4 | BA | +19.784 | +12.639 |
| 5 | AB | +32.459 | +11.531 |
| 6 | BA | +30.249 | +18.651 |
| 7 | AB | −6.086 | +13.216 |
| 8 | BA | −16.677 | +9.220 |

## Scope · 计时范围

December 22, 2026, Linux x64, Node v24.22.3 with two logical CPUs available. The [runner](run.py) builds the upstream workers with the [Linux environment changes](../linux/linux.patch). The SDK worker measures elapsed time around `await harness.start()`. The minimal worker already reports this interval. CLI process startup, imports, profile composition and initialization are inside that window. Worker setup, subsequent requests and shutdown are outside it.

The [driver](launch.mjs) uses a shared scratch CLI copy and the original dependency anchor. Both versions use the same Node module hook, which serves the selected app-boot source from the same location and records a load receipt at exit. No resolver or CLI function was timed internally. Only the two function bodies and their declarations are taken from the [published](../resolver/published-count.mjs) and [candidate](../resolver/candidate-count.mjs) snippets. The counter wrappers are excluded. The app-boot and original persistence module hashes are checked.

Each fresh worker uses a new equal-length home and synthetic workspace. After startup the local adapters exercise four sdk conversations or 100 sdk-minimal turns with 200 assistant messages and 800 successful file reads. All four pilot workers and all 32 measured workers exited zero. Each loaded app-boot once and loaded the original storage module. No remote model was called. No automatic retries were used. Other host load and filesystem caches were uncontrolled. These are launch diagnostics, separate from the Vitest suite scores.

本次只计入调用 `harness.start()` 到初始化返回的时间。各进程启动后的对话、工具调用与关闭不计入启动时长。两边使用同一加载方式和原有压缩设置，未在解析函数中插入计时器。四次预试和三十二次正式执行均成功，预试不参与统计。主机其他负载与文件缓存未受控。

## Verify and rerun · 核验与复测

For offline verification from this directory, use Python 3.10+. The checker recomputes within-pair differences, splits them by order and tests 14 inconsistent edits. It reports aggregate results only with at least six complete pairs per profile.

```sh
python3 -I -B -S -X utf8 check.py
```

For a new run, follow [Linux setup](../linux/README.md) through `--check` in an empty scratch directory. Keep the same shell and skip the three-suite invocation. Set `CPUS` to two permitted logical CPUs. Keep LF line endings for the pinned inputs. The script keeps private logs and a separate summary in a new run directory.

复测时按 Linux 文档在空目录准备依赖，执行到 `--check` 即可。在同一终端继续执行以下命令。请保留失败记录，单独存放含有本地路径的原始日志。

```sh
boot="$lab/../boot"
taskset -c "$CPUS" nice -n 10 python3 -I -B -S -X utf8 "$boot/run.py" "$lab/../resolver" runtime/node_modules
python3 -I -B -S -X utf8 "$boot/check.py" run-*/results.json
```

Independent AI-assisted diagnostic. The plan was written locally before measurement and has no external timestamp. / AI 辅助独立复测，测前方案仅在本地记录。
