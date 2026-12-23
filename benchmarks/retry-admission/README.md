# 重试密集会话的首次历史读取

**Linux 上 10 对中有 9 对用时缩短，配对差值中位数为 −10.15 ms。原版和候选各 50 个正式样本全部超过 250 ms。** 第 9 对候选慢了 24.3 ms。这里只报告一个固定场景，保留原有默认实现。

[逐进程数据](results.json) · [测前方案](plan.md) · [候选补丁](admission.patch) · [原有测试摘要](regression.json) · [复算脚本](check.py) · [另一次重试索引实验](../retry-pairs/)

The candidate was faster in 9 of 10 Linux pairs. The median paired reduction was 3.43%. All 100 measured workers missed 250 ms. The tenth-of-a-millisecond score is the median of five workers. Each difference below compares two such scores. Medians of differences and percentage reductions are computed separately. These are descriptive results on one shared host, with no control for competing load, JIT behavior or caches.

| Pair | Order | A original (ms) | B candidate (ms) | B − A (ms) |
| --- | --- | ---: | ---: | ---: |
| Excluded pilot | AB | 294.8 | 284.2 | −10.6 |
| 1 | AB | 303.4 | 288.8 | −14.6 |
| 2 | BA | 295.3 | 285.9 | −9.4 |
| 3 | AB | 299.1 | 284.0 | −15.1 |
| 4 | BA | 285.1 | 282.9 | −2.2 |
| 5 | AB | 289.8 | 288.0 | −1.8 |
| 6 | BA | 296.5 | 285.6 | −10.9 |
| 7 | AB | 319.9 | 305.0 | −14.9 |
| 8 | BA | 300.6 | 287.9 | −12.7 |
| 9 | AB | 281.1 | 305.4 | +24.3 |
| 10 | BA | 309.4 | 307.4 | −2.0 |

2026 年 12 月 23 日，Linux x64，两个逻辑处理器，Node 24.22.3，npm 0.3.0-rc.4，固定上游 [9e7a095](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b)。原版先跑时差值中位数为 −14.6 ms，候选先跑时为 −9.4 ms。A 与 B 各自十个分数的中位数为 297.8 和 287.95 ms。配对统计须先逐对相减。

[早期预试](earlier-pilot.json)设置了 16 GiB 虚拟地址空间上限。WebAssembly 无法保留所需空间，两次调用各启动了 0 个工作进程。按计划停止，去掉这项限制后换全新目录重启预试，仍固定两核。两次预试都没有进入汇总。计时重测用同一个模块加载钩子，每个进程只加载一次指定版本。10 个有效预试进程和 100 个正式进程的压缩输入和快照记录摘要逐一匹配。所有工作进程退出 0，22 次上游定向测试均因预算断言退出 1。复测程序另有自己的退出码。

## 改动范围

原 JSONL 扫描器在决定是否丢弃尾部数据之前检查各行。物理解码器也独立检查。两次调用都保留。对序号为数字的 `llm/retry` 和 `llm/retry-started`，当前版本没有适用的消息内容与旧语法规则。候选提前结束这一层，避免构造未使用的诊断文本与消息列表。后续仍执行原有行格式和重试生命周期校验。行对象带有 getter 或 Proxy 时，读取属性的差异可能有可观察的影响。若 V4 新增这两类事件的检查，需重新审查此候选。

The [TypeScript diff](admission.patch) applies at the checkout root. The [npm diff](runtime.patch) is for the package root of `@deepseek-ai/dsh-session-format-v3-to-v4`. The experiment loads it in memory on arm B. Both arms keep the original index, storage, compression and resolver. Do not combine these measurements with the [index-only replay](../retry-pairs/). The 30,123-event fixture includes 20,000 retry events in a log of 20,041 frames. All measured workers returned the same snapshot digest. Snapshot equality does not cover other inputs, cancellation or future schema changes.

## 离线复算

在本目录使用 Python 3.10+。第一条复算 Linux 计时、Windows 热循环和回归摘要，另对 14 处不一致的记录逐项检查。后两条需 Node 24.22.3 及现成的 npm 依赖。传入上游源码时还会比较两套 TypeScript 实现。

```sh
python -I -B -S -X utf8 check.py
node test.mjs path/to/runtime/node_modules path/to/upstream
node test.mjs path/to/runtime/node_modules --measure
```

The four-way test compares the original and candidate TypeScript sources and npm modules. Of 2,377 checks, 636 were accepted and 1,741 refused with matching errors, output rows and input preservation. Multiple checks share fixtures. The 1,555 sequence cases cover lengths zero through four over a six-event alphabet, using the unchanged npm lifecycle validator for the TypeScript paths. These checks cover plain data only.

[Windows 局部计时](pilot.txt)在同一热进程中每侧预热六次，然后交替跑 16 对。每次使用 20,000 条合成行，各调用两次行检查。两侧各自中位数为 14.229 和 1.690 ms，配对节省中位数为 12.219 ms。计时不含读文件、解析、解压、关系检查和投影。不能把这组节省从 Linux 首读成绩中扣除。

## 原测试和独立复跑

在 Windows x64 隔离副本中，原版与候选版各运行 [V3 到 V4 格式包](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/session/session-format-v3-to-v4)未改动的 20 个测试文件，两版各通过 407/407，测试名与状态一致。准备了发布版依赖、原有 157 份合成日志夹具，使用 Vitest 4.1.11 单进程串行执行各文件。首次额外开启 `noPropertyAccessFromIndexSignature`，两边都在 validation.ts 和 fork.spec.ts 分别有 11 和 1 条 TS4111 诊断。按上游使用的严格选项复查源码和测试，TypeScript 6.0.3、`noEmit` 与 `skipLibCheck` 均开启，两版通过。完整选项和分文件计数见 [regression.json](regression.json)。离线脚本核对摘要，不会重跑 Vitest。

For an equivalent package test with a prepared upstream development checkout, run from the checkout root before and after applying only the TypeScript patch in a disposable copy. The isolated Windows run used installed rc.4 dependencies. A full monorepo checkout may resolve dependencies differently.

```sh
pnpm exec vitest run --maxWorkers=1 --no-file-parallelism --reporter=json --outputFile=../original.json packages/session/session-format-v3-to-v4/tests
```

Use `../candidate.json` for the second run, with the same checkout and test arguments. Keep both raw reports private. From this lab directory compare the two files with the [local report checker](compare_vitest.py). It normalizes Windows and POSIX paths, preserves repeated case names, checks pass and skip counts, and compares a digest of file names, test names and statuses. The reports alone cannot prove which implementation ran.

```sh
python -I -B -S -X utf8 compare_vitest.py path/to/original.json path/to/candidate.json
```

For new timings, follow [Linux setup](../linux/) through the `--check` command in a fresh scratch directory. Keep the same shell and skip the full-suite invocation. The [driver](run.py) pins the [shared runner](../retry-pairs/run.py) and [hook](../retry-pairs/hook.mjs) and changes only the plan, patch identity, candidate identity and number of pairs. Preserve failures and do not refill incomplete pairs. The verification command below requires all ten pairs and the same fixture and output digests. Raw run directories can contain machine information.

```sh
trial="$lab/../retry-admission"
taskset -c "$CPUS" nice -n 10 python3 -I -B -S -X utf8 "$trial/run.py"
python3 -I -B -S -X utf8 "$trial/check.py" results.json
```

Independent AI-assisted experiment. Upstream code and patches retain the [DeepSeek MIT license](../frames/LICENSE.upstream). Community additions use the [repository license](../../LICENSE).
