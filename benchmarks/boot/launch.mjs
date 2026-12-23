// Appended to the checked Linux runner by run.py. All CLI and resolver copies are scratch files.
const hash = text => createHash('sha256').update(text).digest('hex')
const entry = join(runtime, '@deepseek-ai/dsh-app-boot/lib/index.js')
const persistence = join(runtime, '@deepseek-ai/dsh-session-persistence-jsonl/lib/index.js')
const dest = join(root, 'apps/cli/lib')
const original = read(entry)
assert.equal(original.split(fragments[0]).length, 2)
const variants = { A: original, B: original.replace(fragments[0], () => fragments[1]) }
for (const side of ['A', 'B']) assert.equal(hash(variants[side]), expected.versions[side])
assert.equal(hash(read(persistence)), expected.storage)
assert.equal(hash(read(join(runtime, '@deepseek-ai/dsh-sdk-client/lib/index.js'))), 'bcd985e7bdf8d60b822f076551cbfcce3317e318c6f0b30e2030c4543de7cdef')
assert.equal(process.platform, 'linux')
assert.equal(process.arch, 'x64')
assert.equal(process.version, 'v24.22.3')
assert.equal(availableParallelism(), 2)
function makeCli() {
  const pins = {
    'package.json': 'ba5e70851398da971e5ab454c2d104abaa487890cee60af0ea29ff7e295c9181',
    'lib/bin.js': 'd35e3bd512c438ff509e4b0d0a39fc63d07076d340ea9d6a2a848c3a7c7e74ce',
    'lib/bin-W6I3O0EG.js': '2bd4d727edb90f1cd333a524685292ef1c7a874986bbd0543deb984e3d0d7002',
    'lib/profile-boot.js': 'efa76c2a5a607adf80264a627fce1c2778569420c4035dd1a8d7ee27712f30fb',
    'lib/profile-boot-CNviJeja.js': '7c882bae3a49075290d18406abaad00e1a4ac8c4225c610db4028d51aada4a81',
  }
  mkdirSync(dest, {recursive:true})
  for (const [name, digest] of Object.entries(pins)) {
    assert.equal(hash(readFileSync(join(cli, name))), digest)
    cpSync(join(cli, name), join(root, 'apps/cli', name))
  }
  const bin = join(dest, 'bin.js')
  writeFileSync(bin, read(bin) + "\nimport './loader.mjs'\n")
  replaceOne(join(dest, 'profile-boot-CNviJeja.js'),
    'const INSTALL_ANCHOR = fileURLToPath(new URL("../package.json", import.meta.url));',
    'const INSTALL_ANCHOR = ' + JSON.stringify(join(cli,'package.json')) + ';')
  writeFileSync(join(dest, 'loader.mjs'), [
    'import { registerHooks } from "node:module"',
    'import { readFileSync, writeFileSync } from "node:fs"',
    'import { join } from "node:path"',
    'const target = ' + JSON.stringify(pathToFileURL(entry).href),
    'const log = ' + JSON.stringify(pathToFileURL(persistence).href),
    'let hits=0, storage=false',
    'registerHooks({load(url,context,next){',
    '  if(url===log) storage=true',
    '  if(url!==target) return next(url,context)',
    '  hits++',
    '  return {format:"module",source:readFileSync(new URL("./resolver.js",import.meta.url),"utf8"),shortCircuit:true}',
    '}})',
    'process.once("exit",()=>writeFileSync(join(process.env.DSH_HOME,"modules.json"),JSON.stringify({hits,storage})))',
  ].join('\n'))
}
const outputData = { commit, releaseVersion, node:process.version, platform:process.platform, arch:process.arch,
  availableParallelism:availableParallelism(), versions:expected.versions, storage:expected.storage, planSha256:expected.plan, runs:[] }
function launch(profile, pair, side) {
  const sdk = profile === 'sdk'
  const path = join(dest, 'resolver.js')
  writeFileSync(path, variants[side])
  assert.equal(hash(read(path)), expected.versions[side])
  const dir = mkdtempSync(join(box,'tmp','w-'))
  const name = sdk ? 'first-request/first-request.worker.js' : 'agent-continuation/profile-continuation.worker.js'
  const worker = join(bench,'.dsh-build',name)
  const args = sdk ? [worker,dir] : ['--expose-gc',worker,dir,'profile-continuation']
  const limit = sdk ? 90000 : 60000
  const init = sdk ? 30000 : 15000
  const started = now()
  const p = spawnSync(process.execPath,args,{cwd:root,env:process.env,encoding:'utf8',timeout:limit,
    maxBuffer:4*1024*1024,stdio:['ignore','pipe','pipe']})
  const row = {profile,pair,pilot:pair===0,side,started,finished:now(),exit:p.status,signal:p.signal,
    status:'failed',bootMs:null,initLimitMs:init,workerLimitMs:limit,homeChars:join(dir,'home').length,
    resolverSha256:hash(read(path)),hits:null,storageLoaded:null}
  const file = join(output,profile+'-'+pair+side)
  writeFileSync(file+'.out',p.stdout??'')
  writeFileSync(file+'.err',p.stderr??'')
  if (p.error || p.signal) row.status = p.error?.code === 'ETIMEDOUT' ? 'worker_timeout' : 'spawn_failed'
  else if (p.status !== 0 && p.stderr.includes('initialize timed out after '+init+'ms')) row.status = 'init_timeout'
  else if (p.status !== 0 && p.stderr.includes('timed out after '+init+'ms')) row.status = 'request_timeout'
  else if (p.status === 0) {
    try {
      const used = json(join(dir,'home/modules.json'))
      row.hits = used.hits
      row.storageLoaded = used.storage
      assert.equal(used.hits,1)
      assert.equal(used.storage,true)
      const report = JSON.parse(p.stdout.trim())
      assert(Number.isFinite(report.bootMs) && report.bootMs > 0)
      if (sdk) {
        assert.equal(report.promptToRequestMs.length,4)
        assert(report.promptToRequestMs.every(t=>Number.isFinite(t) && t>=0))
        row.promptToRequestMs=report.promptToRequestMs
      } else {
        assert.equal(report.requests,200)
        assert.equal(report.toolCalls,800)
        for(const k of ['requests','toolCalls','turnsMs','closeMs','totalMs']) row[k]=report[k]
      }
      row.bootMs=report.bootMs
      row.status='complete'
    } catch (error) {
      writeFileSync(file+'.invalid',String(error))
      row.status='invalid'
    }
  }
  outputData.runs.push(row)
  writeFileSync(join(output,'results.json'),JSON.stringify(outputData,null,2)+'\n')
  console.log(profile,pair,side,row.status,row.bootMs)
}
try {
  mkdirSync(output)
  console.log('Output',basename(output))
  await prepare()
  for (let i=0;i<=8;i++) {
    const forward=i===0 || i%2===1
    for (const profile of forward?['sdk','sdk-minimal']:['sdk-minimal','sdk']) {
      for (const side of forward?['A','B']:['B','A']) launch(profile,i,side)
    }
    if (!i) assert(outputData.runs.every(row=>row.status==='complete'),'pilot failed')
  }
  assert.equal(hash(read(entry)),expected.versions.A)
  assert.equal(hash(read(persistence)),expected.storage)
  if (outputData.runs.some(r=>r.status!=='complete')) process.exitCode=1
} finally {
  process.chdir(home)
  for (const link of links.reverse()) unlinkSync(link)
  assert(dirname(box)===home && basename(box).startsWith('.bench-') && realpathSync(box)===box)
  rmSync(box,{recursive:true,force:true,maxRetries:4})
}
