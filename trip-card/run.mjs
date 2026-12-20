/** Run from Windows with Node 24.22.3, a compiled DSH CLI and an offline Python venv. */
import {freemem} from 'node:os'
import {setTimeout as delay} from 'node:timers/promises'
import assert from 'node:assert/strict'
import {execFileSync, execFile, spawnSync} from 'node:child_process'
import {promisify} from 'node:util'
import {mkdirSync, mkdtempSync, writeFileSync, readFileSync} from 'node:fs'
import {join, resolve, dirname} from 'node:path'
import {pathToFileURL} from 'node:url'

import {checkRun} from './check.mjs'

const root = import.meta.dirname
const [repo,cli,python,pnpm] = process.argv.slice(2).map(x=>resolve(x))
assert(pnpm && process.platform==='win32', 'node run.mjs DSH_CHECKOUT DSH_BIN_JS PYTHON_EXE PNPM_CJS')
const commit = '9e7a0955611d0ce6ad198b8b750cbb90ee1d120b'
const path = join(root,'.work')
mkdirSync(path,{recursive:true})
const stage = mkdtempSync(join(path,'trial-'))
const env = {
  HOME:stage,USERPROFILE:stage,TEMP:stage,TMP:stage,TMPDIR:stage,
  LOCALAPPDATA:stage,APPDATA:stage,XDG_CACHE_HOME:stage,XDG_DATA_HOME:stage,XDG_CONFIG_HOME:stage,
  DSH_HOME:join(stage,'home'),DSH_AGENTS_HOME:join(stage,'agents'),DSH_TELEMETRY_DISABLED:'1',
  CI:'1',NO_COLOR:'1',DO_NOT_TRACK:'1',GIT_CONFIG_GLOBAL:'NUL',GIT_CONFIG_NOSYSTEM:'1',
  npm_config_offline:'true',npm_config_cache:stage,npm_config_userconfig:join(stage,'empty.npmrc'),
  npm_config_ignore_scripts:'true',PNPM_CONFIG_OFFLINE:'true',PNPM_CONFIG_IGNORE_SCRIPTS:'true',
  PNPM_CONFIG_STORE_DIR:join(stage,'store'),PNPM_HOME:join(stage,'pnpm'),
  npm_config_registry:'http://127.0.0.1:1/',PNPM_CONFIG_REGISTRY:'http://127.0.0.1:1/',
  PATH:[dirname(python),dirname(process.execPath),resolve(pnpm,'../../../.bin'),join(process.env.SystemRoot,'System32'),'C:/Program Files/Git/cmd','C:/Program Files/PowerShell/7'].join(';'),
}
for (const k of ['SystemRoot','windir','ComSpec','PATHEXT','OS','PROCESSOR_ARCHITECTURE','NUMBER_OF_PROCESSORS'])
  if (process.env[k]) env[k] = process.env[k]
writeFileSync(env.npm_config_userconfig,'')
const opts={env,cwd:stage,windowsHide:true,encoding:'utf8',timeout:150000}
const read=p=>JSON.parse(readFileSync(p,'utf8'))
const pnpmVersion = execFileSync(process.execPath,[pnpm,'--version'],opts).trim()
const cliDir=dirname(dirname(cli))
assert.equal(read(join(cliDir,'package.json')).version,'0.3.0-rc.4')
const version = execFileSync(python,['-I','-B','-c','import sys,tripverify,pydantic,importlib.metadata as m;print(sys.version.split()[0],m.version("tripverify"),pydantic.__version__)'],opts).trim()
assert.equal(version.split(' ')[1],'0.3.0')
execFileSync(process.execPath,[pnpm,'pack','--pack-destination',stage],{...opts,cwd:join(root,'bundle')})
const tarball = join(stage,'dsh-trip-card-0.1.0.tgz')
const profile = 'trip-demo'
const profilePath = join(env.DSH_HOME, 'profiles', profile)
const manifest = () => read(join(profilePath, 'package.json'))
const bundles = () => manifest().dsh.profile.bundles
const dsh = (...args) => execFileSync(process.execPath, [cli, ...args], opts)
dsh('--profile', profile, '--from-default-profile', 'headless', '--dump-config')
const before = bundles()
assert.deepEqual(before, ['@deepseek-ai/dsh-base', '@deepseek-ai/dsh-headless'])

const mock = join(stage, 'mock.ts')
writeFileSync(mock, execFileSync('git', ['-C',repo,'show',commit+':packages/test-support/llm-mock-server/src/index.ts'], opts))
const {startMockLlmServer} = await import(pathToFileURL(mock))
const invoke = promisify(execFile)
const sessions = new Set()

async function sample(id) {
  for (let i = 0; freemem() < 640*1024*1024; i++) {
    assert(i < 30, 'Low free memory. Retry later.')
    await delay(5000)
  }
  const cwd = mkdtempSync(join(stage, 'case-'))
  mkdirSync(join(cwd, '.git'))
  const server = await startMockLlmServer({
    host: '127.0.0.1', port: 0, apiKey: 'offline-fixture', repeatLast: true,
    sequence: id === 'baseline' ? ['success'] : ['tool_call_success','success'],
    toolName: 'trip_card', toolArguments: JSON.stringify({plan: id}), successText: 'END_OF_SCRIPT',
  })
  try {
    const url = new URL('/v1', server.baseURL)
    assert.equal(url.hostname, '127.0.0.1')
    const local = {...env, DEEPSEEK_API_KEY: 'offline-fixture', DEEPSEEK_BASE_URL: url.href}
    const args = [cli, '--profile', profile, '--permission-mode', 'read-only',
      '--approval-policy', 'never', '--json', 'Use only the bundled synthetic itinerary ' + id + '.']
    // execFile rejects on nonzero host exit. A Python exit is part of the tool payload.
    const {stdout} = await invoke(process.execPath, args, {...opts, cwd, env: local})
    const events = stdout.trim().split(/\r?\n/).map(line => JSON.parse(line))
    const {sessionId, value, ...facts} = checkRun(events, id, server.requests)
    assert(!sessions.has(sessionId))
    sessions.add(sessionId)
    const row = {plan: id, hostExit: 0, finals: events.filter(e => e.type === 'final').length, sameSession: sessionId === events.at(-1).sessionId, ...facts}
    if (value !== undefined) {
      const direct = spawnSync(python, ['-I','-B','-X','utf8','-m','tripverify.cli','verify',
        join(root,'bundle','plans',id+'.json'),'--format','json'], opts)
      if (direct.error) throw direct.error
      assert.equal(value.plan, id)
      assert.equal(value.exit, direct.status)
      if (id === 'invalid') {
        assert.equal(direct.stdout.trim(), '')
        assert.deepEqual(value, {plan:id, exit:64, kind:'usage_error', report:null})
      } else {
        const data = JSON.parse(direct.stdout)
        assert.equal(data.plan_id, id)
        assert.equal(data.exit_code, direct.status)
        assert.equal(data.aggregation.run_valid, true)
        assert.equal(value.kind, 'report')
        for (const key of ['budget_total','temporal_consistency','transit_feasibility']) {
          assert.equal(value.report[key], data.verdicts.find(v => v.constraint_id === key).state)
        }
      }
      Object.assign(row, value, {directExit: direct.status, directMatch: true})
    }
    console.log(id, row.status ?? 'absent', row.exit ?? '-', row.report?.budget_total ?? row.error ?? '-')
    return row
  } finally {
    await server.close()
  }
}

const runs = [await sample('baseline')]
console.log(dsh('plugin','--profile',profile,'add',tarball,'--offline','--ignore-scripts'))
const after = bundles()
assert.deepEqual(after, [...before, 'dsh-trip-card'])
assert.match(manifest().dependencies['dsh-trip-card'], /^file:.*dsh-trip-card-0\.1\.0\.tgz$/)
const pkg = join(profilePath, 'node_modules', 'dsh-trip-card')
assert.deepEqual(read(join(pkg,'package.json')), read(join(root,'bundle','package.json')))
for (const name of ['LICENSE','index.js','report.js','cordis.patch.yml','plans/A.json','plans/B.json','plans/C.json','plans/D.json','plans/invalid.json']) {
  assert.deepEqual(readFileSync(join(root,'bundle',name)), readFileSync(join(pkg,name)))
}
for (const id of ['A','B','C','D','invalid','Z']) runs.push(await sample(id))
assert.deepEqual(bundles(), after)
const results = {
  dsh:'0.3.0-rc.4', mock:commit, node:process.version, pnpm:pnpmVersion, pythonTripverifyPydantic:version,
  profile, before, after, addExit:0, freshSessions:sessions.size, runs,
}
const output = join(stage,'results.json')
writeFileSync(output, JSON.stringify(results,null,2)+'\n')
console.log(execFileSync(process.execPath,[join(root,'test.mjs'),output],opts))
console.log('Sandbox:', stage)
