# Windows pwsh output changes Chinese text inside valid JSON

**DSH 0.3.0-rc.4 · Windows 10.0.26300 · PowerShell 7.7.0 · Node 24.22.3 · sample v1**

Related reports include [#4924](https://github.com/deepseek-ai/deepseek-harness/discussions/4924) and [#4777](https://github.com/deepseek-ai/deepseek-harness/discussions/4777). This example checks the actual values returned inside a JSON object.

A single `pwsh` call printed three synthetic samples and its encoding settings. DSH reported a completed tool call, a completed final event and host exit 0. The third local Messages request carried exactly the same changed text as the tool event, including both diagnostics. A JSON parser accepted the third output line.

| Sample | Expected | Received |
| --- | --- | --- |
| ASCII control | `CONTROL_ONLY` | `CONTROL_ONLY` |
| Text | `你好，杭州 ¥80 🎫` | `��ã����� ��80 ??` |
| JSON `code` | `"HZ-01"` | `"HZ-01"` |
| JSON `city` | `"杭州"` | `"����"` |
| JSON `price` | `80` | `80` |
| JSON `ticket` | `"🎫"` | `"??"` |

The host's own stderr was empty. The **tool result** included this section.

```text
[stderr]
InvalidOperation: Cannot create type. Only core types are supported in this language mode.
InvalidOperation: Cannot create type. Only core types are supported in this language mode.
```

## Smallest check

The relevant input reduces to one literal PowerShell command. Inspect the tool event when testing it with a local scripted mock.

```powershell
Write-Output '{"code":"HZ-01","city":"杭州","price":80,"ticket":"🎫"}'
```

For a deterministic local run without model access, use the harness below. It adds the ASCII and text controls, followed by the shell version, `[Console]::OutputEncoding.CodePage` and `$OutputEncoding.CodePage`. The single-line subset above is illustrative. The captured run used the full command in [observed.json](observed.json).

## Check the saved evidence offline

Run `node verify.mjs` in this directory. It parses the saved output line, checks each field, both diagnostics and equality with the recorded mock request content. Success means the recorded observation is internally consistent. It does not establish that any other machine will reproduce it.

## Run locally with existing dependencies

Use Windows, PowerShell 7, Node 24.22.3, a local [upstream checkout](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b) with LF source files, and an existing npm installation of `@deepseek-ai/dsh@0.3.0-rc.4` including its Windows dependencies. The harness checks SHA-256 digests of the upstream mock, CLI entry and local PowerShell executor. It imports the upstream TypeScript mock directly. No package installation is performed.

From this folder in a disposable PowerShell process, supply the two local paths and run the following. The script keeps its temporary home, cache and synthetic workspace under the newly created directory.

```powershell
$upstream = (Resolve-Path 'C:\path\to\deepseek-harness').Path
$bin = (Resolve-Path 'C:\path\to\node_modules\@deepseek-ai\dsh\lib\bin.js').Path
$scriptFile = (Resolve-Path '.\repro.mjs').Path
$work = (New-Item -ItemType Directory -Path ("run-" + (Get-Date -Format yyyyMMdd-HHmmssfff))).FullName
$env:HOME = $env:USERPROFILE = $env:TEMP = $env:TMP = $env:TMPDIR = $work
$env:LOCALAPPDATA = $env:APPDATA = $env:XDG_CACHE_HOME = $env:NPM_CONFIG_CACHE = $work
$env:DSH_HOME = Join-Path $work 'dsh'
$env:DSH_AGENTS_HOME = Join-Path $work 'agents'
$env:POWERSHELL_TELEMETRY_OPTOUT = $env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DSH_TELEMETRY_DISABLED = $env:DO_NOT_TRACK = $env:NODE_DISABLE_COMPILE_CACHE = '1'
$env:OTEL_SDK_DISABLED = 'true'
Set-Location -LiteralPath $work
node $scriptFile $upstream $bin .\result.json
```

The CLI uses `--profile headless --permission-mode read-only --approval-policy never --json`. Its environment is assembled from an allowlist and a dummy key. The Messages server listens on 127.0.0.1 with an ephemeral port. One scripted tool call precedes a fixed final response. The runner checks the original command, event order, call identifier, completion and returned tool content. It preserves the entire tool string. Compare `checks` in the new report to the table. A healthy result would preserve all fields and the complete text. Share only a reviewed report, never the temporary workspace.

## Interpretation and regression coverage

This run reported `7.7.0 / 936 / 65001`. The [executor](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/shell/pwsh-local/src/index.ts#L32-L41) describes a UTF-8 collector and prepends two encoding assignments. The observed console code page differs from UTF-8. The mismatch and two diagnostics are consistent with unsuccessful initialization. No raw shell bytes were captured, so the exact conversion step remains unconfirmed. The changed text is already present in the event and reaches the local mock. No live model was contacted.

An earlier local comparison skipped initialization based on the PowerShell major version alone. It still reported `936 / 65001` and the same changed text, with both diagnostics gone. That separate comparison is context only. This harness runs the unmodified release and contains no patch.

The [executor test](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/shell/pwsh-local/tests/executor.spec.ts#L233-L244) checks the argument prefix. A useful additional end-to-end assertion would compare the original Unicode values with both the tool result and the next Messages request, while preserving genuine stderr and exit markers. The existing upstream test suite was not run here.
