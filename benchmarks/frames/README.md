# 小帧 Zstandard 压缩实验

**实验候选，保留默认实现。** [这份补丁](small-frame.patch)只改变 `compressZstdFrame` 的压缩调用。输入至多 8,192 字节时在调用线程同步压缩，超过则沿用原来的异步方法。函数继续返回 Promise，两条路径都开启帧校验和。8 KiB 是实验参数，尚未证明它适合其他机器或多会话场景。

This experimental patch uses synchronous compression for inputs of at most 8 KiB. Both encoders retain Zstandard checksums. Synchronous work can delay other sessions on the same event loop. Keep the default until concurrent latency and CPU cost are measured.

## 先用 Node 24 复核

在本仓库根目录执行下列命令。只读本地文件，无需安装依赖、运行 DSH、提供账户或联网。

```sh
node benchmarks/frames/check.mjs
```

[检查脚本](check.mjs)先核对两份补丁和[候选函数节选](codec.mts)的 SHA-256，再把原异步编码与候选编码逐项比较。Windows x64、Node 24.22.3 上，15 对输入中 10 对的压缩字节发生了变化。每一帧都保留校验和，30 帧交替拼接后按序解码，解压内容与输入逐字节一致。不同 Node 版本可能生成不同的压缩字节。

- 30 个单独改动末位校验和的完整帧均在解码时被拒绝。仅扫描帧边界无法验证校验和。
- 已有完整帧后分别附加 1 字节、3 字节和仅缺最后一个校验字节的帧，扫描器在三种情况下都定位到同一个截断起点。完整帧解码拒绝缺校验字节的尾帧。只对已判定截断的尾帧解码前缀，可取回一行完整的中文与表情符号记录，余下半行不计入恢复结果。
- 脚本另查无效帧头。它在内存中演示截断恢复。真实持久化层的写回、重试和回滚由下方原有测试覆盖。

## 隔离对照

[Windows 复核记录](report.json) · [回归测试补丁](small-frame-test.patch) · [固定上游源码](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/session/session-persistence-jsonl/src/zstd.ts)

| 检查 | 原版 | 候选版 |
| --- | ---: | ---: |
| TypeScript 6.0.3 严格检查，`--noEmit` | 通过 | 通过 |
| 原有 `zstd.spec.ts` | 50/50 | 50/50 |
| 原有 `zstd.compat.spec.ts` | 1/1 | 1/1 |
| 新增压缩分支检查 | 5/9 | 9/9 |

新增测试用 Vitest 记录 Node 原函数的实际调用。原版 4 项失败均出现在要求走同步方法的断言，分别为空串和恰好 8,192 字节的 ASCII、中文及 Buffer。它们的校验标志、解压内容断言已经通过。用例还包括 8,193 字节、表情符号和 1 MiB 输入。2,731 个“汉”仅占 2,731 个 UTF-16 码元，UTF-8 编码却有 8,193 字节，须走异步方法。因此先用 `input.length` 排除明显超长的输入，再用 `Buffer.byteLength` 检查实际字节数。

两次都在全新短路径副本检查两个持久化包的源码，包含三份测试、共享契约及依赖类型。源码别名指向本地副本，其他运行时包复用本机 npm 0.3.0-rc.4 发布产物。Vitest 4.1.11 限制为同时一个工作进程，各文件串行执行，使用独立临时目录。严格检查启用了 `skipLibCheck`，未运行整个上游项目、完整覆盖率检查或 Node 26。

## 在已有上游开发环境里复跑

另取一份可丢弃的上游 `9e7a095` 工作树，按上游说明备好依赖。以下为等价的工作区复跑步骤，示例假定两份补丁放在该工作树的上一级目录。在工作树根目录先只加测试，预期新增套件出现上述 4 处失败。

```sh
git apply --check ../small-frame-test.patch
git apply --check ../small-frame.patch
git apply ../small-frame-test.patch
pnpm exec vitest run --maxWorkers=1 --no-file-parallelism packages/session/session-persistence-jsonl/tests/zstd
```

随后加实现补丁并运行相同的三个测试文件。

```sh
git apply ../small-frame.patch
pnpm exec vitest run --maxWorkers=1 --no-file-parallelism packages/session/session-persistence-jsonl/tests/zstd
```

**适用范围。** 补丁沿用既有日志格式，不动落盘顺序、同步写回、检查点、回滚和恢复流程。它会在 Promise 返回前占用调用线程。多会话并发、连续密集的小帧、慢 CPU、事件循环尾延迟和跨版本读写仍需独立验证。不能从本页功能测试推断性能收益。

非官方、AI 辅助。源码节选和原有代码遵循 [DeepSeek MIT](LICENSE.upstream)，改动与来源见 [NOTICE](NOTICE)。
