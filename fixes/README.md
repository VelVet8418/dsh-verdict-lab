# DSH 插件教程勘误与余额显示复现

**非官方社区复核，AI 辅助编写和测试。** 适用于 DeepSeek Harness [0.3.0-rc.4，9e7a095](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/package.json#L1-L10)。该提交的[贡献指南](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/CONTRIBUTING.zh.md#L9-L12)建议通过 Discussions 报告问题，暂不接收外部 PR。两个补丁可单独审阅，涉及的上游内容沿用 [MIT 许可](LICENSE.upstream)。

## 离线复跑

准备上述提交的干净 Git 工作树，按上游锁文件装好工作区依赖。实测 Windows、Node 24.22.3（完整 ICU 78.3）、Git 2.48.1。上游指定 pnpm 11.28.5。脚本使用工作树里的 commander 15.0.0、big.js 7.0.1 和翻译检查模块的依赖。将下方路径换成工作树根目录，在本目录分别执行两条命令。

```sh
node run.mjs ../deepseek-harness before
node run.mjs ../deepseek-harness after
```

| 检查 | 原版不符 | 补丁后不符 |
| --- | ---: | ---: |
| 英中两版各两条命令 | 4/4 | 0/4 |
| 6 个模拟地区各 17 个输入 | 16/102 | 0/102 |
| 复现脚本退出码 | 1 | 0 |

[脚本](run.mjs)用 `git show` 读取固定提交，在临时目录直接运行两份 TypeScript 源文件，结束后清理。`after` 先检查并应用两份补丁。两轮都故意把 `--profile demo` 追加在包名后作对照，因而成功的一轮也会打印一次缺参错误。脚本不安装插件、不启动 DSH。

## 插件发布教程

[英文](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/docs/user/develop/basic/publish.md#L185-L186)和[中文](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/docs/user/develop/basic/publish.zh.md#L185-L186)末尾的示例漏写必填选项。按[上游测试](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/apps/cli/tests/args.spec.ts#L122-L141)，`add` 起的参数转交 pnpm。遗漏选项或把它放在包名后，[解析器](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/apps/cli/src/args.ts#L187-L216)都返回 `{mode: 'exit', exitCode: 1}`。实际 CLI 由 [runCli](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/apps/cli/src/bin.ts#L29-L34) 设置进程退出码。

[publish.patch](publish.patch) 沿用同页的 `demo`。把 `your-package` 换成真实包名。按[示例清单](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/docs/user/develop/basic/publish.md#L36-L43)打包且未改名时，在压缩包所在目录使用第二条。

```sh
dsh plugin --profile demo add your-package
dsh plugin --profile demo add ./dsh-hello-plugin-0.1.0.tgz
```

四处修订后均返回 `mode=plugin`、`profile=demo`，`args` 只含 `add` 和目标。脚本按[配对规范](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/docs/i18n/README.md#L30-L44)复算并比对双语记录。本轮另在隔离副本运行上游 `verify-translation-pairing.ts`，原版和补丁版均通过这一对文档的检查。未跑全仓 `doc-sync`。

此前独立的 Windows 离线实测中，`pnpm pack` 生成了上述文件，源码 `runCli` 安装后退出 0，`--dump-config` 可见 `dsh-hello-plugin`。本轮未重复打包、安装或检查配置，未测试插件启动。

## 余额数字显示

[讨论 #8178](https://github.com/deepseek-ai/deepseek-harness/discussions/8178) 已涉及德语地区的双句点和负数。本轮补充西班牙语分组阈值与负数进位对照。[格式函数](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/client/ui-settings-account/src/client/formatBalance.ts#L10-L21)按默认地区分组整数，再固定拼接句点和小数。

| 模拟默认地区 | 输入 | 原版 | [balance.patch](balance.patch) 后 |
| --- | --- | --- | --- |
| es-ES | `1234.56999` | `¥1234.56` | `¥1,234.56` |
| es-ES | `12345.678` | `$12.345.67` | `$12,345.67` |
| de-DE | `-999.994` | `-$999.99` | `-$999.99` |
| de-DE | `-999.995` | `-$1.000.00` | `-$1,000.00` |

脚本读取[上游 12 组样例](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/client/ui-settings-account/tests/formatBalance.client.spec.ts#L4-L12)，加 5 个边界输入。只在 `Number` 和 `BigInt` 的 `toLocaleString` 缺少地区参数时传入测试地区，保留显式地区和原生 ICU 格式化。原版 en-US、zh-CN 各 0 处不符，de-DE、pt-BR、fr-FR、es-ES 各 4 处，法语分组符为窄不换行空格。

跨地区沿用上游测试字面值是一项假设。若期望统一使用逗号分组，补丁用 `BigInt(integer).toLocaleString('en-US')`，保留现有小数处理。本轮只测 Node 函数，未运行浏览器、Vitest 或真实账户，不能据此判断账务变化或线上影响范围。
