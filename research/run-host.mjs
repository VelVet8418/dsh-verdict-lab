/** Rebuild selected DeepSeek Harness Host benchmarks and run each file serially in a fresh directory. */
import { createHash } from 'node:crypto'
import { spawnSync } from 'node:child_process'
import { cpSync, existsSync, globSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, unlinkSync, writeFileSync } from 'node:fs'
import { availableParallelism, cpus, freemem, release, totalmem } from 'node:os'
import { basename, dirname, join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { strict as assert } from 'node:assert'

const releaseVersion = '0.3.0-rc.4'
const commit = '9e7a0955611d0ce6ad198b8b750cbb90ee1d120b'
const files = ['first-request', 'agent-continuation', 'session-open']
const [sourceArg, runtimeArg, ...chosen] = process.argv.slice(2)
assert(sourceArg && runtimeArg, 'node run.mjs <upstream> <runtime-node_modules> [first-request] [agent-continuation] [session-open]')
const check = chosen.length === 1 && chosen[0] === '--check'
const suites = chosen.length && !check ? chosen : ['session-open']
assert(suites.every(id => files.includes(id)) && new Set(suites).size === suites.length)
assert.equal(process.versions.node.split('.')[0], '24')
const source = realpathSync(sourceArg)
const runtime = realpathSync(runtimeArg)
const tools = join(source, 'node_modules')
const home = realpathSync(import.meta.dirname)
const read = path => readFileSync(path, 'utf8')
const json = path => JSON.parse(read(path))
const version = folder => json(join(folder, 'package.json')).version
const cli = join(runtime, '@deepseek-ai/dsh')
assert.equal(version(cli), releaseVersion)
assert.equal(version(join(source, 'apps/cli')), releaseVersion)
assert(existsSync(join(cli, 'lib/bin.js')))
const toolVersions = { tsdown: '0.22.2', vitest: '4.1.11', vite: '8.2.2', 'vite-tsconfig-paths': '6.1.1', typescript: '6.0.3', tar: '7.5.22' }
for (const [name, expected] of Object.entries(toolVersions)) assert.equal(version(join(tools, name)), expected, name)

// Identify the exact benchmark code without hashing generated output or checkout line endings.
const inputs = ['benchmarks/tsdown.config.ts','benchmarks/package.json','vitest.bench.config.ts','vitest.shared.ts',
  'scripts/test-proxy-environment.ts','packages/util/http-proxy/src/policy.ts',
  ...globSync(['benchmarks/support/*.ts','benchmarks/session-open/*.ts','benchmarks/first-request/*.ts',
    'benchmarks/agent-continuation/*.ts','packages/api/session-controller/src/**/*.ts',
    'packages/session/session-persistence-jsonl/src/**/*.ts'], {cwd: source})]
  .map(path => path.replaceAll('\\','/')).sort()
const digest = createHash('sha256')
for (const path of inputs) digest.update(path + '\n' + read(join(source, path)).replaceAll('\r\n','\n') + '\n')
assert.equal(digest.digest('hex'), 'e148a6ad6e1485821188b9e7807e47358636f097c1074170744b571f33c6ca95', 'unexpected benchmark source')
const runtimeLock = json(join(runtime, '..', 'package-lock.json'))
for (const pkg of ['dsh','dsh-llm','dsh-agent','dsh-session','dsh-session-persistence-jsonl','dsh-session-store']) {
  const name = '@deepseek-ai/' + pkg
  assert.equal(version(join(runtime, name)), releaseVersion, name)
  assert.equal(runtimeLock.packages['node_modules/' + name].version, releaseVersion)
}
if (check) {
  console.log('Matched ' + inputs.length + ' upstream inputs, tool versions and runtime manifests for ' + commit)
  process.exit(0)
}

const box = mkdtempSync(join(home, '.bench-'))
const root = join(box, 'run')
const bench = join(root, 'benchmarks')
const links = []
const now = () => new Date().toISOString()
const output = join(home, basename(box).replace('.bench-', 'run-'))
const metadata = { commit, releaseVersion, toolVersions, started: now(), runtime: {
  platform: process.platform, arch: process.arch, os: release(), node: process.version, v8: process.versions.v8,
  cpu: cpus()[0].model.trim(), availableParallelism: availableParallelism(),
  memoryMiB: Math.round(totalmem() / 2 ** 20), freeMiBAtStart: Math.round(freemem() / 2 ** 20),
}, runs: [] }
function save() {
  writeFileSync(join(output, 'results.json'), JSON.stringify(metadata, null, 2) + '\n')
}
function link(target, local) {
  mkdirSync(dirname(local), {recursive: true})
  symlinkSync(target, local, process.platform === 'win32' ? 'junction' : 'dir')
  links.push(local)
}
function copy(path) {
  const from = join(source, path)
  const to = join(root, path)
  cpSync(from, to, { recursive: true, filter: file => !['node_modules', '.dsh-build', '.dsh-report'].includes(basename(file)) })
}
function replaceOne(file, find, replacement) {
  const text = read(file)
  assert.equal(text.split(find).length, 2, 'unexpected source in ' + basename(file))
  writeFileSync(file, text.replace(find, replacement))
}
function cleanEnvironment() {
  const env = {
    PATH: [dirname(process.execPath), join(process.env.SystemRoot,'System32'), process.env.SystemRoot].join(';'), npm_config_offline: 'true', DO_NOT_TRACK:'1',
    HOME: box, USERPROFILE: box, APPDATA: join(box, 'appdata'), LOCALAPPDATA: join(box, 'appdata-local'),
    TMP: join(box, 'tmp'), TEMP: join(box, 'tmp'), TMPDIR: join(box, 'tmp'), XDG_CACHE_HOME: join(box, 'cache'),
    DSH_HOME: join(box, 'dsh'), DSH_AGENTS_HOME: join(box, 'agents'), DSH_TELEMETRY_DISABLED: '1',
    RAYON_NUM_THREADS: '2', NO_COLOR: '1', GIT_CONFIG_NOSYSTEM: '1', GIT_CONFIG_GLOBAL: join(box, 'empty-gitconfig'),
  }
  for (const key of ['SystemRoot', 'WINDIR', 'COMSPEC', 'PATHEXT']) if (process.env[key]) env[key] = process.env[key]
  for (const key of ['TMP', 'APPDATA', 'LOCALAPPDATA', 'DSH_HOME', 'DSH_AGENTS_HOME', 'XDG_CACHE_HOME']) mkdirSync(env[key])
  process.env = env
}
async function prepare() {
  mkdirSync(root)
  process.chdir(root)
  cleanEnvironment()
  link(runtime, join(box, 'node_modules'))
  link(cli, join(root, 'apps/cli'))
  for (const name of Object.keys(toolVersions)) link(join(tools, name), join(root, 'node_modules', name))
  for (const path of ['vitest.bench.config.ts', 'vitest.shared.ts', 'scripts/test-proxy-environment.ts',
    'packages/util/http-proxy/src/policy.ts', 'benchmarks/support', 'benchmarks/package.json', 'benchmarks/tsdown.config.ts']) copy(path)
  writeFileSync(join(root, 'package.json'), '{"private":true,"type":"module"}\n')
  writeFileSync(join(root, 'tsconfig.base.json'), '{"compilerOptions":{"target":"ES2024","module":"ESNext","moduleResolution":"Bundler"}}\n')
  writeFileSync(join(bench, 'tsconfig.host.json'), '{"extends":"../tsconfig.base.json"}\n')
  for (const suite of suites) copy('benchmarks/' + suite)
  // The SDK replaces the child environment. Keep all child temporary writes inside its private home.
  for (const relative of ['first-request/first-request.worker.ts','agent-continuation/profile-continuation.worker.ts']) {
    const path = join(bench, relative)
    if (existsSync(path)) replaceOne(path, 'USERPROFILE: home,', "USERPROFILE: home, TEMP: home, TMP: home, TMPDIR: home, APPDATA: home, LOCALAPPDATA: home, DSH_TELEMETRY_DISABLED: '1', SystemRoot: process.env.SystemRoot, WINDIR: process.env.WINDIR, COMSPEC: process.env.COMSPEC, PATHEXT: process.env.PATHEXT, GIT_CONFIG_NOSYSTEM: '1', GIT_CONFIG_GLOBAL: process.env.GIT_CONFIG_GLOBAL, npm_config_offline: 'true', DO_NOT_TRACK: '1', XDG_CACHE_HOME: home,")
  }
  const { build } = await import(pathToFileURL(join(tools, 'tsdown/dist/index.mjs')))
  const configs = (await import(pathToFileURL(join(bench, 'tsdown.config.ts')))).default
  if (suites.includes('session-open')) {
    copy('packages/session/session-persistence-jsonl/src')
    copy('packages/api/session-controller/src')
  }
  const { extract } = await import(pathToFileURL(join(tools, 'tar/dist/esm/index.min.js')))
  const integrity = {
    'dsh-agent-loop-testkit': 'HjS4cj9Xos0YcY2F4crYVxTUW6HK2Sn82+ozwxZuhGzlHRNwpCUf4A/mCY98HvnxIRWQYyYmcOhkmq2L2d5nsg==',
    'dsh-sdk-client': 'oW/46fbZEbFu1zypCjonI2CVk+8z6/G3xc2w11mZgfKj3dtZbxdAd2x/Ca1OCrRzRP7zdvCQ2F+S6/HW8MP8aw==',
    'dsh-tool-testkit': 'dato58oAF1azNtEY8BUSHqMKWtBJhPPxrd11yact5mUQ96zxPMwE5ig2+HyWe+9McX4fgbfpIEDwjT7IhgsmrA==',
  }
  mkdirSync(join(home,'cache'), {recursive:true})
  for (const [pkg, digest] of Object.entries(integrity)) {
    const file = join(home,'cache',pkg + '.tgz')
    assert.equal(createHash('sha512').update(readFileSync(file)).digest('base64'), digest)
    const dir = join(root, 'node_modules/@deepseek-ai', pkg)
    mkdirSync(dir, {recursive:true})
    await extract({file, cwd: dir, strip:1})
    assert.equal(version(dir), releaseVersion)
  }
  for (const suite of suites) {
    const config = configs.find(item => item.outDir === '.dsh-build/' + suite)
    assert(config)
    await build({ ...config, cwd: bench, config: false })
  }
  // Save the workers' JSON after they exit, from Vitest. This change is made after compiling every worker.
  const launcher = join(bench, 'support/built-worker.ts')
  replaceOne(launcher, "import { spawn } from 'node:child_process'", "import { spawn } from 'node:child_process'\nimport { appendFileSync } from 'node:fs'\nimport { basename } from 'node:path'")
  replaceOne(launcher, 'resolve({ report, exitCode, signal, timedOut, stderr })',
    "appendFileSync('workers.jsonl', JSON.stringify({ worker: basename(options.worker), mode: options.args?.[1], heapLimitMb: options.heapLimitMb, report, exitCode, signal, timedOut }) + '\\n')\n        resolve({ report, exitCode, signal, timedOut, stderr })")
}
function lines(path) {
  if (!existsSync(path)) return []
  return read(path).split(/\r?\n/).filter(Boolean).map(line => JSON.parse(line))
}
function run(suite, attempt) {
  const started = now()
  const name = suite + '-' + attempt
  const raw = join(root, 'workers.jsonl')
  if (existsSync(raw)) unlinkSync(raw)
  const args = [join(tools, 'vitest/vitest.mjs'), 'run', '--config', 'vitest.bench.config.ts',
    '--maxWorkers=1', '--no-file-parallelism', 'benchmarks/' + suite + '/' + suite + '.bench.ts']
  console.log('Running', name, started)
  const child = spawnSync(process.execPath, args, {
    cwd: root, env: process.env, windowsHide: true, encoding: 'utf8', timeout: 900000, maxBuffer: 20 * 1024 * 1024
  })
  if (child.error) throw child.error
  const payloads = child.stdout.split(/\r?\n/).filter(line => line.startsWith('{')).map(line => JSON.parse(line))
  const reports = join(bench, '.dsh-report')
  const results = lines(join(reports, 'results.jsonl'))
  const workers = lines(raw)
  const entry = { suite, attempt, started, finished: now(), exitCode: child.status, signal: child.signal, workers: workers.length, results }
  if (existsSync(join(reports, 'report.html'))) cpSync(join(reports, 'report.html'), join(output, name + '.html'))
  writeFileSync(join(output, name + '.json'), JSON.stringify({ workers, payloads }, null, 2) + '\n')
  metadata.runs.push(entry)
  save()
  console.log(JSON.stringify(entry))
  if (child.status !== 0) {
    console.error(child.stderr.slice(0, 4000))
    console.error(child.stdout.split(/\r?\n/).filter(line => !line.startsWith('{')).join('\n').slice(-1800))
  }
  return entry
}
try {
  mkdirSync(output)
  await prepare()
  for (const suite of suites) {
    const initial = run(suite, 1)
    if (initial.exitCode === 0) continue
    const repeat = run(suite, 2)
    if (repeat.exitCode !== 0) process.exitCode = 1
  }
  console.log('Result directory', basename(output))
} finally {
  process.chdir(home)
  for (const link of links.reverse()) unlinkSync(link)
  assert(dirname(box) === home && basename(box).startsWith('.bench-'))
  rmSync(box, { recursive: true, force: true, maxRetries: 4 })
}
