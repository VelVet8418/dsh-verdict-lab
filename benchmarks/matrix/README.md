# Linked resolution on Linux · Linux 链接解析回归

[Upstream snapshot](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/boot/app-boot) · [Patch and license](../resolver/NOTICE) · [Results](results.json)

2026-12-22 · Linux x64 · Node v24.22.3 · Python 3.10.12 · one serial run per variant

| Check | Original + test | Candidate + test |
| --- | ---: | ---: |
| Original linked-resolution matrix, unfiltered | 4,800 / 4,800 | 4,800 / 4,800 |
| Three original profile suites | 247 / 247 | 247 / 247 |
| New call-count regression | failed as expected | passed |
| Installed / local calls in each of two registrations | 2 / 1 | 1 / 1 |
| TypeScript check exit code | 0 | 0 |

The file-symlink test that encountered EPERM on Windows passed in both Linux runs. No tests were skipped. The new assertion checks registration-local reuse. It gives no estimate of wall-clock gains. TypeScript covers app-boot source and the new test with strict options and skipLibCheck. The [runner](run.py) uses a small Vitest config and npm dependencies outside the upstream workspace. These results cover only the listed files.

两个版本均跑完全部 4,800 条矩阵用例和 247 条相关测试。Linux 的文件符号链接用例通过，Windows 的 EPERM 记录仍然保留。新增用例核对两次独立注册中的调用次数。结果支持单次注册内复用，不能据此推断端到端提速或全仓兼容性。

## Reproduce · 复现

Run the first command from this directory to verify the published summary, version list and patch digests offline. Raw reports are local to each run. The second block generates new reports and audits their exit codes, test titles with multiplicity, matrix coverage and exact expected failure. Use an LF checkout of this lab, Linux x64 with Node v24.22.3, Python 3.10+ and Git. The install steps require network access. [Direct versions](versions.json) are checked. Transitive versions can vary.

第一条命令只校验发布摘要及文件指纹。第二组命令在独立临时目录重新运行并审计原始报告。请使用 LF 换行，保留临时目录以便复查。

```sh
python3 -I -B -S -X utf8 check.py
```

```sh
set -eu
lab=$PWD
work=$(mktemp -d)
cd "$work"
git -c core.autocrlf=false clone --no-checkout https://github.com/deepseek-ai/deepseek-harness.git source
git -C source -c core.autocrlf=false checkout --detach 9e7a0955611d0ce6ad198b8b750cbb90ee1d120b
mkdir runtime tools
(cd runtime && npm install --ignore-scripts --no-audit --no-fund --save-exact @deepseek-ai/dsh@0.3.0-rc.4 @deepseek-ai/dsh-agent-loop-testkit@0.3.0-rc.4 @deepseek-ai/dsh-tool-testkit@0.3.0-rc.4 @deepseek-ai/dsh-sdk-client@0.3.0-rc.4)
(cd tools && npm install --ignore-scripts --no-audit --no-fund --save-exact vitest@4.1.11 vite@8.2.2 typescript@6.0.3 @types/node@22.20.1 @types/semver@7.8.0 undici-types@8.9.0)
python3 -I -B -S -X utf8 "$lab/run.py" source runtime/node_modules tools/node_modules trial
python3 -I -B -S -X utf8 "$lab/check.py" trial > observed.json
cmp "$lab/results.json" observed.json
```

Independent AI-assisted reproduction. No upstream endorsement or merge is implied. / AI 辅助的独立复现。
