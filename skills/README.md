# 为什么子目录里的 Skill 没有出现？

**先看项目根，再看技能格式，最后看调用方式。** 在 Windows headless 里，如果从 `repo/lab/src` 启动，最近的 Git 根在 `repo`，DSH 会找 `repo/.dsh/skills` 和 `repo/.agents/skills`。把文件仅放在 `lab` 或 `src` 下的相同目录，直接输入 `/lab-check` 也不会自动改用那一层。

这个自测核对了 [#16131](https://github.com/deepseek-ai/deepseek-harness/discussions/16131) 和 [#12050](https://github.com/deepseek-ai/deepseek-harness/discussions/12050) 中的目录问题。后者在 Linux 0.2.1-rc.5 的两个目录使用了同一个名字。这里给每层各放两个**不同名**的技能，排除重名覆盖，再单独验证同名规则。当前文档明确规定只选一个项目根，是否应当逐层合并属于产品设计问题。

## 先跑两组

在 Windows 上把 [check-skills.mjs](check-skills.mjs) 放到**不在任何 Git 工作树内**的独立可写目录。这是“无 Git”对照的前提。准备 Node.js 24、Git、包含指定提交的 DSH 源码仓库和已经安装完整依赖的 npm CLI `@deepseek-ai/dsh@0.3.0-rc.4`。运行前将示例中的两个路径换成自己的路径。

```powershell
$source = '..\deepseek-harness'
$cli = '..\runtime\node_modules\@deepseek-ai\dsh\lib\bin.js'
node .\check-skills.mjs $source $cli .\quick.json quick
```

预期末行 `2/2 passed`。对比 `git-child` 和 `no-git`，两组 cwd 都在第三级，只有前者在顶层执行过 `git init`。若想同时核对优先级、格式、手动触发和工具行为，执行完整自测。

```powershell
node .\check-skills.mjs $source $cli .\new-results.json
```

输出文件必须是新文件。每组单独启动一次 headless，互不复用会话。脚本从指定提交用 `git show` 读取[官方模拟服务](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/test-support/llm-mock-server/src/index.ts)，仅监听本机回环地址，使用合成凭据。每轮新建项目、用户目录、临时目录、`DSH_HOME` 与 `DSH_AGENTS_HOME`，关闭遥测，使用只读权限和禁止审批。结束后清理自建夹具。脚本不会改动源仓库、安装包或接入在线模型。

## 最小可用技能

在选中的项目根创建 `.agents/skills/lab-check/SKILL.md`，或将同样内容保存为 `.agents/skills/lab-check.md`。二选一即可。

```markdown
---
name: lab-check
description: 核对实验步骤
---

逐项列出复现实验所需要的输入。
```

在 headless 提示词中写 `请用 /lab-check 核对步骤`。若技能仅面向某个子项目，可在仓库根用独立名字区分用途。把本地技能放进隔离用户根会扩大可见范围，不能据此获得子项目专属作用域。

## 读懂结果

2026-12-20，Windows，Node 24.22.3，npm CLI 0.3.0-rc.4，规则与模拟服务固定在 [9e7a095](https://github.com/deepseek-ai/deepseek-harness/commit/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b)。[results.json](results.json) 记录完整实测，12 组全部通过。**catalog** 是首个请求中 `<available_skills>` 里出现的测试简介标识。**body** 是该请求中 `<skill_content>` 内的正文标识。测试会检查技能名和标识相互对应，忽略随包的其他技能。模拟服务固定回答，不根据它“说自己会什么”作判断。

### 一棵树，三种项目根

每层分别在 `.dsh/skills` 和 `.agents/skills` 放技能，编号 0、1。另有两个合成用户根 `UD`、`UA`，每组均可见。每次逐个点名全部八个技能。下表只列首个请求中出现的项目技能。

| 用例 | 放置 .git 的目录 | 启动位置 | 简介和正文 |
| --- | --- | --- | --- |
| git-root | repo | repo | TOP0、TOP1 |
| git-child | repo | repo/lab/src | TOP0、TOP1 |
| nested-git | repo 和 repo/lab | repo/lab/src | MID0、MID1 |
| no-git | 无 | repo/lab/src | LEAF0、LEAF1 |

同一层的文件在换成对应项目根时能被读取，进一步排除格式错误。依据见[根目录选择](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/skill/skill-filesystem/src/discover.ts#L150-L186)与[官方格式及优先级](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/skill/skill-filesystem/README.zh.md#L36-L56)。

### 重名与布局

- **rank** 把四个名字分别从不同层级开始重复放置。PD、PA、UD、UA 依次代表项目 .dsh、项目 .agents、用户 DSH 和用户 agents。标识前两位是该名字首次放置的位置，后两位是实际来源。PDPD、PAPA、UDUD、UAUA 表示最靠前的来源分别胜出。还在 PD 和 UD 放两组同名文件。项目项仅允许手动调用时只注入 HIGHA，仅允许模型调用时只显示 HIGHB 简介。两种情况都不会回退到普通用户项 LOWA、LOWB。
- **layout** 检查目录包 DIR 和顶层 Markdown 文件 FLAT、OTHERFLAT。分类子目录里的 `category/<name>/SKILL.md` 及缺少 description 的条目均未出现在简介或正文中。

依据见[扫描深度](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/skill/skill-filesystem/src/discover.ts#L228-L241)、[上游优先级测试](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/skill/skill-filesystem/tests/skill-filesystem.spec.ts#L189-L218)、[无效格式测试](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/skill/skill-filesystem/tests/skill-filesystem.spec.ts#L267-L297)和[调用前的筛选](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/skill/tool-skill/src/index.ts#L237-L271)。本次未配置 custom 根。

### 简介可见、用户显式调用、模型工具调用是三项独立观察

| 技能 | 首个请求有简介 | 用户输入 /name 有正文 | 模拟模型调用 skill |
| --- | --- | --- | --- |
| allow-demo，默认 BOTH | 有 | 有 | 未测 |
| manual-demo，disable-model-invocation 为 true，USER | 无 | 有 | SKILL_NOT_MODEL_INVOCABLE |
| model-demo，user-invocable 为 false，MODEL | 有 | 无 | 成功返回 MODEL |
| off-demo，同时设置上述两项，OFF | 无 | 无 | 未测 |

- **plain / explicit** 对比普通文字与四个 `/name`。普通提及没有自动注入正文。真实模型是否选择另行加载取决于模型，这里未测。
- **boundary / punctuation** 在句中写两次独立的 `/manual-demo` 只注入一次。写成 `/manual-demo，核验` 或 `/allow-demo/refs` 均不触发。中文逗号不属于空白。
- **model-read / model-denied** 只由模拟服务指定一次 `skill` 工具调用。核对 CLI 事件、调用 ID、返回状态及后续请求里的同一结果。被拒绝时工具返回错误，最终回答仍能正常出现，故不能只看 final。

依据见[手势边界](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/skill/tool-skill/src/index.ts#L465-L488)、[手动调用测试](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/skill/tool-skill/tests/tool-skill.spec.ts#L1376-L1455)、[模型工具测试](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/skill/tool-skill/tests/tool-skill.spec.ts#L1234-L1263)。这些上游单测仅作为预期依据，未在这里运行。

## 失败时先看哪一项

主进程退出码为 0 且每行 ok 为 true 才通过。目录或正文不符时对比 expected。若出现 failure，timeout 是子进程超时，cli_exit 指进程退出，assertion 表示会话、请求、工具或返回数据不符，runtime 表示执行环境或夹具异常。line 指向自测脚本，可据此定位具体检查。没有得到有效请求的组不能据此断言“技能未发现”。本测试仅覆盖 Windows headless 的全新会话，不外推到 TUI、Web、远程宿主或热更新。
