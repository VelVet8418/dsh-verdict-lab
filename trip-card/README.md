# Trip Card · DSH 原生工具示例

**非官方项目，AI 辅助编写和测试。** 面向 Windows 上的 DeepSeek Harness 0.3.0-rc.4。工具 `trip_card` 用本机 TripVerify 检查五份自编合成行程。示例只返回 JSON，不提供图形界面。

**两张票刚好花完预算了吗？** A 里第一张票 40 元，第二张价格缺失。C 只把第二张票明确设为 0 元。两次 Python 都退出 0，但只有 C 能确认总价在预算内。B 把预算降到 39 元，第一张票就已超支。虽然 DSH 会话和工具调用都完成了，B 仍返回以下结果。

```json
{"plan":"B","exit":1,"kind":"report","report":{"budget_total":"VIOLATED","temporal_consistency":"SATISFIED","transit_feasibility":"UNDECIDABLE"}}
```

## 最快复核

在本目录用 Node 24 运行 `node .\test.mjs`。无须装包、联网或提供凭据。它测试摘要逻辑的 3 个正常分支、16 个异常输入和 16 个事件流或回传错误，再对照 [实测摘要](results.json) 检查下表。这一步不会重跑 DSH。仅运行合成测试可用 `node .\test.mjs --unit`。

| [输入](bundle/plans) | 相对 A 的改动 | Python 退出码 | 预算 | 时间 | 交通 |
|---|---|---:|---|---|---|
| A | 预算 40，已知 40，另有一项未知 | 0 | 未定 | 满足 | 未定 |
| B | 预算降为 39 | 1 | 违反 | 满足 | 未定 |
| C | 第二张票为 0 | 0 | 满足 | 满足 | 未定 |
| D | 第二场提前到 10:15，第一场 10:30 结束 | 1 | 未定 | 违反 | 未定 |
| invalid | 空对象 | 64 | 无报告 | 无报告 | 无报告 |

[插件](bundle/index.js) 用 `defineTool` 注册。必填参数 `plan` 限定为表内五个值，调用者不能指定文件或命令。工具通过 `execFile` 启动 PATH 中的 `python.exe`，参数固定为 `-I -B -X utf8 -m tripverify.cli verify <包内文件> --format json`。这里的 `exit` 是工具自己报告的 Python 退出码。确认信任插件、解释器和依赖后再运行，宿主的只读权限设置无法隔离插件本身的代码。

[摘要函数](bundle/report.js) 核对计划编号、报告格式、执行有效性、退出码及各项判词，只摘录三项。单项 `UNDECIDABLE` 表示判断该项的证据不足。退出 64 且标准输出为空时返回 `usage_error`，也可能是参数或文件问题。无法采信的报告返回 `unknown`，例如数据冲突或超时。两者的 `report` 都是 `null`。这里没有查票、调用地图或评估真实出行。

## 在隔离目录重跑 DSH

已测 Windows x64、Node 24.22.3、pnpm 11.28.5、Python 3.12.4、TripVerify 0.3.0、Pydantic 2.14.4。运行器按 Windows 默认位置查找 Git 和 PowerShell 7。建议用短路径，在全新目录中准备环境。已有对应依赖及上游 Git 对象可跳过下面的联网准备。

从本示例目录执行下列 PowerShell 命令。**准备步骤需要联网**，会在同级新建独立的 `trip-deps`，下载 Git 对象、安装 npm 依赖并新建 Python 虚拟环境。完整 DSH 安装较大。这里给出依赖准备参考，实测复用了预装环境。

```powershell
$deps = '..\trip-deps'
New-Item -ItemType Directory -Path $deps -ErrorAction Stop
git init -q --bare "$deps\source"
git -C "$deps\source" fetch --depth=1 https://github.com/deepseek-ai/deepseek-harness.git 9e7a0955611d0ce6ad198b8b750cbb90ee1d120b
npm install --prefix "$deps\runtime" @deepseek-ai/dsh@0.3.0-rc.4 @deepseek-ai/dsh-tools@0.3.0-rc.4
npm install --prefix "$deps\tools" pnpm@11.28.5
py -3.12 -m venv "$deps\py"
& "$deps\py\Scripts\python.exe" -m pip install tripverify==0.3.0 pydantic==2.14.4
```

依赖齐备后，以下一条命令执行离线复跑。按需替换 Git 仓库、CLI、Python 和 pnpm 四个路径。pnpm 由 npm 本地安装，需保留其同级 `node_modules\.bin\pnpm.cmd`。

```powershell
node .\run.mjs ..\trip-deps\source ..\trip-deps\runtime\node_modules\@deepseek-ai\dsh\lib\bin.js ..\trip-deps\py\Scripts\python.exe ..\trip-deps\tools\node_modules\pnpm\bin\pnpm.cjs
```

### 安装影响

[运行器](run.mjs) 每次在本目录的 `.work/trial-*` 中设置独立 HOME、临时目录、缓存、DSH_HOME 和 DSH_AGENTS_HOME，禁用 DSH 遥测。只在这个新环境里执行以下步骤。

1. 由 `pnpm pack` 生成 `dsh-trip-card-0.1.0.tgz`。用 `dsh --profile trip-demo --from-default-profile headless --dump-config` 初始化一次，随后验证工具尚未出现。**避免直接在已有 profile 上执行初始化命令，它会重置该 profile。**
2. 执行 `dsh plugin --profile trip-demo add <本地压缩包> --offline --ignore-scripts`。profile 新增本地文件依赖、锁文件和安装内容，原有 base 与 headless 后追加 `dsh-trip-card`。pnpm 报 peer 依赖警告，实测安装退出 0。已核对安装后清单、插件源码、补丁和输入。
3. 每题在新进程中用同一个 profile 启动 `--permission-mode read-only --approval-policy never --json`，不再传 `--patch`。新摘要位于末行打印的目录下，文件名为 `results.json`。原有示例摘要保持不变。确认无需留存后可删除该次 `trial-*` 目录，其中含安装包、profile、模拟会话与本地路径，不要上传。

### 验收范围

2026-12-20 本地脚本实测安装前 1 次、安装后 6 次 headless，使用 7 个独立会话。[事件断言](check.mjs) 要求宿主退出成功、唯一开头 `session` 与唯一末尾 `final` 具有相同非空 ID，完成原因为 `completed`，末尾文本与模拟脚本相符。安装后的每题均核对一次调用和一次结果的先后顺序、`callId`、后续请求的 `tool_use_id` 和回传文本。模拟服务跨进程重复使用 `mock-call-1`，只在各自会话中配对。

- 五份预设都返回 `completed`，逐项与独立 Python 进程比对退出码和三项判词或空报告。预设外的 Z 触发 `ToolArgsError`，工具状态为 `error`，会话仍完成。
- 本机回环地址 `127.0.0.1`、随机端口与占位密钥用于[固定提交的上游模拟服务](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/test-support/llm-mock-server/src/index.ts)。工具调用和结束文本由模拟脚本指定，未使用真实模型，未测自主选工具、跨平台兼容、并发、重启系统或 npm 发布。
- 参阅 [DSH 打包与安装](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/docs/user/develop/basic/publish.zh.md)、[headless 事件说明](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/bundle/headless/README.md) 与 [TripVerify 0.3.0](https://pypi.org/project/tripverify/0.3.0/)。外部宿主、模拟服务和检查器均不随项目分发。本项目的程序、文档和合成样例采用 [MIT 许可](bundle/LICENSE)，包保留 `private: true` 防止误发 npm。
