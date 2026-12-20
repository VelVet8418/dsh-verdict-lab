# 49 个进程都退出 0，哪些预算仍然失败？

Windows x64，Node 24.22.3，DeepSeek Harness [9e7a095](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b)，SDK 与 CLI 均为 npm 0.3.0-rc.4。非官方局部复测，AI 辅助。使用上游基准的合成历史、本地适配器和实际宿主，无远程模型、真实工作区或既有会话。

## 先复算

在仓库根目录运行 `python -I -B -X utf8 research/audit_timings.py`。用[逐进程时长](host-timings.json)复算 9 个中位数与预算，核对 45 个测量进程和 4 个准备进程的计数、SDK 消息与文件调用计数。核对通过表示与记录一致。每个文件中的上游校准测试单独计数。

| 上游测量项 | 预算 ms | 第一次 ms | 整文件重试 ms |
| --- | ---: | ---: | ---: |
| 首个新对话比后续多等待多久 | 250 | 113.03 | 通过后未重试 |
| 对 800 轮历史构建 40 个请求 | 297 | 241.47 | **395.86** |
| 恢复会话，再跑 20 轮工具调用 | 1,125 | 792.06 | **1,240.31** |
| 首次及重复列举 16 个子会话 | 1,125 | 67.22 | 82.54 |
| 启动 sdk-minimal 并跑 100 轮 | 7,000 | **19,400.20** | **20,303.90** |

[首次请求](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/benchmarks/first-request/first-request.bench.ts)对每个进程先算首次时长减去随后三次的中位数，再取五个差值的中位数。差值分别为 151.19、346.65、113.03、80.39、61.87 ms。计时从提交提示开始，到本地适配器收到请求，不含初始化。这次文件退出 0，含参考值测试共 2/2 通过。此前使用源码编译的 SDK 预试两次在初始化达到 30 秒上限，换用发布版 SDK 的[另一次测试](first-request.json)在首个 worker 初始化时收到输入关闭，DSH 退出 3221225477。没有拿单进程小样或失败轮次补齐任何样本。SDK 来源、机器负载和启动环境有差异，早期失败原因未确定。

[长会话](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/benchmarks/agent-continuation/agent-continuation.bench.ts)两轮分别 12/13、10/13 通过，均退出 1，包含 9 项参考值或校准测试和 4 项测量。每轮 22 个进程，2 个创建数据，余下每个测量项各取 5 个。第二轮工具耗时先超预算，后面的保留堆断言没有执行。表内只复核经过时间。

**最值得别人复验的是最后一行。** [sdk-minimal 样本](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/benchmarks/agent-continuation/profile-continuation.worker.ts#L53-L85)每个包含 200 次本地请求与 800 次真实合成文件读取。10 个样本各自扣除启动和关闭，执行阶段最短仍为 12,123.40 ms。仅消除启动等待也不足以让这些样本达到 7 秒的总预算。这是同一台 Windows 电脑上的描述性观察。未控制其他程序、磁盘缓存或电源状态，不能推断是哪个组件造成，亦未比较版本或官方 CI。

## 重新测量

在单独的短路径 Windows 空目录准备 Node 24、pnpm 11.28.5、npm 和 Git。复制 [run-host.mjs](run-host.mjs) 到该目录。下列联网步骤供没有依赖的读者参考，实测复用了已有工具、npm 运行库和三份缓存。只固定了直接包、工具版本和三个缓存包的字节，并未承诺重建时所有间接依赖版本相同。

```powershell
git clone --no-checkout https://github.com/deepseek-ai/deepseek-harness.git upstream
git -C upstream checkout --detach 9e7a0955611d0ce6ad198b8b750cbb90ee1d120b
pnpm --dir .\upstream install --frozen-lockfile --ignore-scripts
npm install --prefix .\runtime --ignore-scripts --no-audit --no-fund @deepseek-ai/dsh@0.3.0-rc.4
New-Item -ItemType Directory .\cache
foreach ($p in 'dsh-agent-loop-testkit','dsh-sdk-client','dsh-tool-testkit') {
  Invoke-WebRequest "https://registry.npmjs.org/@deepseek-ai/$p/-/$p-0.3.0-rc.4.tgz" -OutFile ".\cache\$p.tgz"
}
```

以下步骤仅在本地运行。先核对 83 个上游输入的合并摘要及运行库，再串行执行两个指定文件。正式运行还会校验缓存 SHA-512。整文件失败会自动重试一次，第二次仍失败时脚本以 1 退出。保留每轮新建的 `run-*` 文件，分享前仅提取必要字段。

```powershell
node .\run-host.mjs .\upstream .\runtime\node_modules --check
node .\run-host.mjs .\upstream .\runtime\node_modules first-request agent-continuation
```

[上游工作约定](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/benchmarks/AGENTS.md)。使用隔离的新目录、显式的 Windows 子进程变量和关闭遥测的开关。SDK 通过 `dshHome` 指定独立目录。以最小 TypeScript 配置让产品包解析至 npm 的编译产物，按原 tsdown 条目构建。编译后只给 Vitest 的启动助手加写盘记录。保留样本数、计时范围和超时。没有运行完整的工作区基准套件。
