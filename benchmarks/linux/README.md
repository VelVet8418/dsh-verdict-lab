# Linux Host benchmarks · Linux 宿主基准

On December 22, 2026, retry-heavy first history exceeded the 250 ms budget in all ten samples across two attempts. The workload had 30,123 events, including 20,000 retry events. All other timed endpoints were within budget. Both session files exited 1. All 111 workers exited 0. The runner retried the entire failing file once and exited 1.

12 月 22 日，重试密集场景的首次历史读取连续两轮超出 250 毫秒预算。10 个样本均超标，其他计时指标均在预算内。111 个工作进程均正常退出。会话打开文件两次均因预算断言失败而退出 1，整组最终退出 1。

| Suite | Vitest | Workers | Observation |
| --- | ---: | ---: | --- |
| first-request | 2 / 2 | 5 | First minus median of three later prompts, median 48.6 ms |
| agent-continuation | 13 / 13 | 22 | Profile median 2,933.3 ms with 200 requests and 800 tool calls per sample |
| session-open 1 | 18 / 19 | 42 | Retry-heavy first history 302.4 ms |
| session-open 2 | 18 / 19 | 42 | Retry-heavy first history 302.1 ms |

[Host samples](host.json) · [Session samples](session-open.json) · [Pinned upstream](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/benchmarks) · [Runner](../../research/run-host.mjs) · [Linux changes](linux.patch)

Each session attempt includes one fixture worker, 35 normal-heap measurements across seven cases, and six separate completions under a 128 MiB old-space limit. The phase tests each cover three windows, giving 11 timed endpoints per attempt. `rawMs` retains worker precision. Session scores follow upstream's one-decimal report. A worker success and a passing budget assertion measure different things.

Linux x64 with two logical CPUs available to Node, Node v24.22.3 and npm release 0.3.0-rc.4. The isolated runner builds selected workers from 83 pinned inputs, records reports after worker exit and runs files serially with synthetic histories and a local adapter. The patch changes the environment for Linux. Source budgets, timeouts and retries are unchanged. No model API, upstream CI, resolver patch or whole-repository benchmark was involved. Hardware, load and caches were uncontrolled across machines.

每次会话测试含一个准备进程、七组各五个常规样本和六个旧生代上限为 128 MiB 的独立检查。两组阶段测试各含三个计时窗口，因此共有 11 项指标。此处保留工作进程原始精度及上游按一位小数报告的计时。不同机器的硬件、负载和缓存未受控，不能将差异归因于操作系统或解析器补丁。

## Verify · 离线校验

Run in this directory with Python 3.10+. Rechecks samples, medians, stage sums, workloads, budgets, worker totals, hashes and ten negative controls. No benchmarks run.

```sh
python3 -I -B -S -X utf8 check.py
```

## Reproduce · 独立复测

Use a clean Linux x64 environment with Node v24.22.3, npm, Git, curl, Python 3.10+ and LF checkouts. Run from this directory. Set CPUS to two allowed logical CPUs. Setup uses public packages. Direct tool versions and three archive hashes are checked. Other transitive dependencies may vary. Keep all raw reports and machine metadata private.

在干净的 Linux 环境中从本目录执行，按实际可用的两个逻辑处理器设置 CPUS。准备依赖需要联网。请保留失败轮次，勿直接公开含机器信息的原始报告。

```sh
set -eu
umask 077
lab=$PWD
work=$(mktemp -d)
cd "$work"
cp "$lab/../../research/run-host.mjs" .
git -c core.autocrlf=false apply --check "$lab/linux.patch"
git -c core.autocrlf=false apply "$lab/linux.patch"
echo "1c2e5a936315ff31cf6a3b7fbfbd3d4e2c1ab6db5f7312ecf6b44b8fda48cdc4  run-host.mjs" | sha256sum -c -
git -c core.autocrlf=false clone --no-checkout https://github.com/deepseek-ai/deepseek-harness.git source
git -C source archive 9e7a0955611d0ce6ad198b8b750cbb90ee1d120b apps/cli/package.json benchmarks/tsdown.config.ts benchmarks/package.json benchmarks/support benchmarks/first-request benchmarks/agent-continuation benchmarks/session-open \
  vitest.bench.config.ts vitest.shared.ts scripts/test-proxy-environment.ts packages/util/http-proxy/src/policy.ts \
  packages/api/session-controller/src packages/session/session-persistence-jsonl/src LICENSE > source.tar
mkdir upstream runtime cache home tmp
tar -xf source.tar -C upstream
(cd runtime && npm install --ignore-scripts --no-audit --no-fund --save-exact @deepseek-ai/dsh@0.3.0-rc.4 @deepseek-ai/dsh-agent-loop-testkit@0.3.0-rc.4 @deepseek-ai/dsh-tool-testkit@0.3.0-rc.4 @deepseek-ai/dsh-sdk-client@0.3.0-rc.4)
(cd upstream && npm install --ignore-scripts --no-audit --no-fund --save-exact \
  tsdown@0.22.2 vite-tsconfig-paths@6.1.1 vitest@4.1.11 vite@8.2.2 typescript@6.0.3 tar@7.5.22)
for pkg in dsh-agent-loop-testkit dsh-sdk-client dsh-tool-testkit
do
  curl -fsSL "https://registry.npmjs.org/@deepseek-ai/$pkg/-/$pkg-0.3.0-rc.4.tgz" -o "cache/$pkg.tgz"
done
CPUS=2,3
export HOME="$work/home" TMPDIR="$work/tmp" XDG_CACHE_HOME="$work/cache"
export UV_THREADPOOL_SIZE=2 RAYON_NUM_THREADS=2 DSH_TELEMETRY_DISABLED=1 DO_NOT_TRACK=1
node run-host.mjs upstream runtime/node_modules --check
status=0
taskset -c "$CPUS" nice -n 10 node run-host.mjs upstream runtime/node_modules \
  first-request agent-continuation session-open > bench.out 2> bench.err || status=$?
echo "Runner exit $status"
```

[extract.py](extract.py) is the capture-specific reducer. It checks the observed failure shape, worker reports and upstream aggregates. It deliberately stops on different outcomes. Keep new results separate even if this step rejects them. The following command expects one fresh run directory.

下方脚本只复核本文记录的结果模式。独立复测若有不同结论，请单独保留其记录。

```sh
python3 -I -B -S -X utf8 "$lab/extract.py" run-*/ bench.err reduced
```

Independent AI-assisted reproduction. / AI 辅助的独立复现。
