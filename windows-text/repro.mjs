// Windows-only. Use the pinned upstream mock and the released CLI, unmodified.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync, mkdtempSync, mkdirSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { release } from 'node:os'
import { promisify } from 'node:util'
import { execFile } from 'node:child_process'

const ref = '9e7a0955611d0ce6ad198b8b750cbb90ee1d120b'
const [checkout, entry, destination] = process.argv.slice(2)
assert.equal(process.platform, 'win32')
assert.match(process.version, /^v24\./)
assert(checkout && entry && destination, 'node repro.mjs <upstream> <bin.js> <new-report.json>')
const cli = resolve(entry)
const hash = path => createHash('sha256').update(readFileSync(path)).digest('hex')
const version = JSON.parse(readFileSync(resolve(dirname(cli), '../package.json'))).version
assert.equal(version, '0.3.0-rc.4')
const mock = resolve(checkout, 'packages/test-support/llm-mock-server/src/index.ts')
const hashes = {
  mock: hash(mock),
  bin: hash(cli),
  executor: hash(resolve(dirname(cli), '../../dsh-pwsh-local/lib/index.js'))
}
assert.deepEqual(hashes, {
  mock: '58d1e7552c6789a8e4d400d1ca2d18c3018ae8555f4569f93fa601358b3863f2',
  bin: 'd35e3bd512c438ff509e4b0d0a39fc63d07076d340ea9d6a2a848c3a7c7e74ce',
  executor: 'efccbd90816c8158a072b82f41bfb39f3e962681b1d61f8a11a5cfe03abe03dd'
})
const { startMockLlmServer } = await import(pathToFileURL(mock).href)
const expected = {
  ascii: 'CONTROL_ONLY',
  text: '你好，杭州 ¥80 🎫',
  record: { code: 'HZ-01', city: '杭州', price: 80, ticket: '🎫' }
}
const command = [
  "Write-Output '" + expected.ascii + "'",
  "Write-Output '" + expected.text + "'",
  "Write-Output '" + JSON.stringify(expected.record) + "'",
  'Write-Output "$($PSVersionTable.PSVersion) / $([Console]::OutputEncoding.CodePage) / $($OutputEncoding.CodePage)"'
].join('; ')
const home = mkdtempSync(join(process.cwd(), 'sample-'))
const folder = name => { const path = join(home, name); mkdirSync(path); return path }
const cwd = folder('workspace')
mkdirSync(join(cwd, '.git'))
const key = 'synthetic-example-only'
const marker = 'END_OF_TEXT_EXAMPLE'
const flags = ['--profile', 'headless', '--permission-mode', 'read-only', '--approval-policy', 'never', '--json']
const server = await startMockLlmServer({
  host: '127.0.0.1', port: 0, apiKey: key, sequence: ['tool_call_success', 'success'],
  repeatLast: true, toolName: 'pwsh', successText: marker,
  toolArguments: JSON.stringify({ command, description: 'Print a synthetic ticket example.' })
})
try {
  const endpoint = new URL('/v1', server.baseURL)
  assert.equal(endpoint.hostname, '127.0.0.1')
  const allowed = ['SystemRoot', 'windir', 'ComSpec', 'PATHEXT', 'OS', 'ProgramFiles', 'ProgramFiles(x86)',
    'PROCESSOR_ARCHITECTURE', 'NUMBER_OF_PROCESSORS', 'PATH']
  const env = {
    ...Object.fromEntries(allowed.filter(k => process.env[k]).map(k => [k, process.env[k]])),
    HOME: home, USERPROFILE: home, APPDATA: folder('roaming'), LOCALAPPDATA: folder('local'),
    TMP: home, TEMP: home, TMPDIR: home, XDG_CACHE_HOME: folder('cache'), NPM_CONFIG_CACHE: folder('npm'),
    DSH_HOME: folder('dsh'), DSH_AGENTS_HOME: folder('agents'), NODE_DISABLE_COMPILE_CACHE: '1',
    DSH_TELEMETRY_DISABLED: '1', DO_NOT_TRACK: '1', OTEL_SDK_DISABLED: 'true', NO_COLOR: '1',
    POWERSHELL_TELEMETRY_OPTOUT: '1', DOTNET_CLI_TELEMETRY_OPTOUT: '1',
    GIT_CONFIG_GLOBAL: 'NUL', GIT_CONFIG_NOSYSTEM: '1', GIT_TERMINAL_PROMPT: '0', GIT_OPTIONAL_LOCKS: '0',
    DEEPSEEK_API_KEY: key, DEEPSEEK_BASE_URL: endpoint.href
  }
  // Keep the event loop free for the loopback server. Nonzero host exits throw.
  const { stdout, stderr } = await promisify(execFile)(process.execPath,
    [cli, ...flags, 'Print the fixed offline text example once.'],
    { cwd, env, windowsHide: true, timeout: 120000, maxBuffer: 3_000_000, encoding: 'utf8' })
  if (stderr) process.stderr.write(stderr)
  const events = stdout.trimEnd().split(/\r?\n/).map(line => JSON.parse(line))
  const one = type => {
    const rows = events.filter(e => e.type === type)
    assert.equal(rows.length, 1, type)
    return rows[0]
  }
  const session = one('session'), call = one('tool_call'), result = one('tool_result'), final = one('final')
  assert(session === events[0] && session.sessionId && session.sessionId === final.sessionId)
  assert(resolve(session.cwd) === cwd && final === events.at(-1))
  assert(call.tool === 'pwsh' && call.input.command === command && call.callId && call.callId === result.callId)
  assert(events.indexOf(call) < events.indexOf(result) && events.indexOf(result) < events.indexOf(final))
  assert(result.status === 'completed' && !result.error && !events.some(e => e.truncated))
  assert(final.reason.kind === 'completed' && final.text === marker)
  const text = result.result
  const lf = s => s.replaceAll('\r\n', '\n').replace(/\n$/, '')
  const echoes = []
  for (const request of server.requests) {
    const parts = request.body.messages.flatMap(m => Array.isArray(m.content) ? m.content : [])
    const matches = parts.filter(p => p.type === 'tool_result' && p.tool_use_id === call.callId)
    if (!matches.length) continue
    const [part] = matches
    assert(matches.length === 1 && !part.is_error && request.attempt > 1)
    const content = typeof part.content === 'string' ? part.content : part.content.map(b => b.text).join('')
    assert.equal(content, text)
    echoes.push({ attempt: request.attempt, content })
  }
  assert(echoes.length > 0)
  const [ascii, body, line, shell] = lf(text).split('\n')
  assert.match(shell, /^\d+\.\d+\.\d+(?:\.\d+)? \/ \d+ \/ \d+$/)
  let parsed = null, jsonParsed = false
  try { parsed = JSON.parse(line); jsonParsed = true } catch { /* Preserve the line in the full tool result. */ }
  const checks = { ascii: ascii === expected.ascii, text: body === expected.text, jsonParsed,
    fields: Object.fromEntries(Object.entries(expected.record).map(([k,v]) => [k, parsed?.[k] === v])) }
  const report = { format: 1, ref, hashes, version, node: process.version, os: release(), flags,
    expected, command, hostExit: 0, hostStderr: stderr, toolStatus: result.status, toolResult: text,
    requests: server.requests.length, echoes, final: final.reason.kind, shell, parsed, checks }
  writeFileSync(destination, JSON.stringify(report, null, 2) + '\n', { flag: 'wx' })
  console.log(JSON.stringify(report, null, 2))
} finally {
  await server.close()
}
