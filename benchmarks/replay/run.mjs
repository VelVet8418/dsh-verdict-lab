// Offline paired diagnostic on the shipped sdk-minimal profile. No live provider.
import assert from 'node:assert/strict'
import { join, dirname } from 'node:path'
import { spawnSync } from 'node:child_process'
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, symlinkSync, unlinkSync, writeFileSync } from 'node:fs'
import { freemem } from 'node:os'
import { setup } from './variants.mjs'

const [mode, modules, sdkPath] = process.argv.slice(2)
const counts = { pilot: 1, trace: 4, compare: 8 }
assert(Object.hasOwn(counts, mode) && modules, 'node run.mjs <pilot|trace|compare> <runtime/node_modules> [sdk-client-folder]')
assert.equal(process.version, 'v24.22.3')
const runtime = realpathSync(modules)
const sdk = realpathSync(sdkPath ?? join(runtime, '@deepseek-ai/dsh-sdk-client'))
const base = mkdtempSync(join(realpathSync('.'), 'trial-'))
const trace = mode !== 'compare'
const read = p => JSON.parse(readFileSync(p, 'utf8'))
const plan = Array.from({ length: counts[mode] }, (_, i) =>
  (i % 2 ? ['after', 'before'] : ['before', 'after']).map(variant => ({ pair: i + 1, variant }))).flat()
const output = { mode, node: process.version, platform: process.platform, arch: process.arch, trace, plan, runs: [] }
const save = () => writeFileSync(join(base, 'results.json'), JSON.stringify(output, null, 2) + '\n')
console.log('Directory', base)
function clean(home) {
  const env = {
    HOME: home, USERPROFILE: home, DSH_HOME: home, DSH_AGENTS_HOME: join(home, 'agents'),
    TMPDIR: home, TMP: home, TEMP: home, APPDATA: home, LOCALAPPDATA: home,
    XDG_CACHE_HOME: home, XDG_CONFIG_HOME: home, npm_config_cache: home,
    DSH_TELEMETRY_DISABLED: '1', DSH_TELEMETRY: '0', OTEL_SDK_DISABLED: 'true', DO_NOT_TRACK: '1',
    GIT_CONFIG_GLOBAL: join(home, 'empty-gitconfig'), GIT_CONFIG_NOSYSTEM: '1', GIT_TERMINAL_PROMPT: '0',
    NO_COLOR: '1', npm_config_offline: 'true',
    PATH: dirname(process.execPath) + ':/usr/bin:/bin',
  }
  for (const key of ['SystemRoot', 'WINDIR', 'COMSPEC', 'PATHEXT']) if (process.env[key]) env[key] = process.env[key]
  if (process.platform === 'win32') env.PATH = [dirname(process.execPath), join(env.SystemRoot, 'System32'), env.SystemRoot].join(';')
  return env
}
function run(item) {
  // Both sides have equal-length synthetic paths.
  const dir = mkdtempSync(join(base, 'w-'))
  const home = join(dir, 'home')
  if (process.platform === 'win32') assert(home.length <= 105, 'use a shorter scratch directory')
  mkdirSync(home)
  const pins = setup(dir, runtime, sdk, item.variant, trace)
  for (const name of ['model.mjs', 'worker.mjs']) cpSync(join(import.meta.dirname, name), join(dir, name))
  const link = join(dir, 'node_modules')
  const job = { ...item, pins, freeMiB: Math.round(freemem() / 2 ** 20), started: new Date().toISOString() }
  symlinkSync(runtime, link, process.platform === 'win32' ? 'junction' : 'dir')
  try {
    const p = spawnSync(process.execPath, ['--expose-gc', join(dir, 'worker.mjs')], {
      cwd: dir, env: clean(home), timeout: 60_000, encoding: 'utf8', windowsHide: true,
      maxBuffer: 4 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe'],
    })
    job.exit = p.status
    job.finished = new Date().toISOString()
    writeFileSync(join(dir, 'stderr.txt'), p.stderr ?? '')
    writeFileSync(join(dir, 'stdout.txt'), p.stdout ?? '')
    job.status = 'failed'
    if (p.error || p.signal) job.status = p.error?.code === 'ETIMEDOUT' ? 'worker_timeout' : 'spawn_failed'
    else if (p.status === 0) {
      job.report = JSON.parse(p.stdout.trim())
      assert.deepEqual(read(join(home, 'used.json')), ['log.js', 'resolver.js'])
      if (trace) {
        const { rows, sizes } = read(join(home, 'frames.json'))
        const tools = rows.filter(r => r[1] === 'tool/call')
        assert.equal(tools.length, 800)
        assert(rows.every(r => r.length === 9 && r.slice(2).every((n, i) => Number.isFinite(n) && (!i || n >= r[i + 1]))))
        const totals = list => Array.from({ length: 6 }, (_, i) => list.reduce((s, r) => s + r[i + 3] - r[i + 2], 0))
        job.report.frames = { count: sizes.length, small: sizes.filter(n => n <= 8192).length,
          appends: rows.length, tools: tools.length, stagesMs: totals(rows), toolStagesMs: totals(tools) }
      }
      job.status = 'complete'
    } else if ((p.stderr ?? '').includes('profile time limit')) job.status = 'profile_timeout'
    else if ((p.stderr ?? '').includes('initialize timed out after 15000ms')) job.status = 'init_timeout'
    else if ((p.stderr ?? '').includes('timed out after 15000ms')) job.status = 'request_timeout'
    output.runs.push(job)
    save()
    console.log(item.pair, item.variant, job.status, job.report?.turnsMs, job.report?.frames?.small)
    if (p.error || p.signal || (mode === 'pilot' && job.status === 'failed')) throw new Error('inspect the private stderr.txt')
  } finally {
    if (existsSync(link)) unlinkSync(link)
  }
}
save()
for (const item of plan) run(item)
output.finished = new Date().toISOString()
save()
if (output.runs.some(job => job.status !== 'complete')) process.exitCode = 1
