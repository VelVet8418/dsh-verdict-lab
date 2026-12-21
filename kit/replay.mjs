// Windows-only scripted integration. Keep this runner and score.py outside each case.
import { execFile as exec, execFileSync } from 'node:child_process'
import { promisify } from 'node:util'
import { tmpdir } from 'node:os'
import { join, dirname, resolve, basename } from 'node:path'
import { copyFile, cp, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import {digest,sha256,extract,echoState,rendered,normalize,warning} from './evidence.mjs'
import assert from 'node:assert/strict'

const SOURCE = '9e7a0955611d0ce6ad198b8b750cbb90ee1d120b'
const CITE = '41901a0614ffc6d47b5c9cf0420be3de99465ad9'
const CASES = ['A','B','C','D','B78','C79','D1059','C001','A1100','Cmissing','Cboth',
               'invalid','T3-11','T1-99','T4-01','long','noTool','maxTokens']
const mode=process.argv[2]
const directOnly=mode==='--direct'
const quick=mode==='--controls'
if (![mode==='--all',directOnly,quick].some(Boolean))
  throw Error('Choose --all, --direct or --controls')
const [cli, python, cite, output] = process.argv.slice(3).map(s => resolve(s))
assert(output && process.platform === 'win32' && basename(python).toLowerCase() === 'python.exe',
  'node replay.mjs --all CLI_JS_OR_EXE PYTHON_EXE CITE_GIT NEW_CAPTURE_JSON (Windows)')
const run = promisify(exec)
const {stat} = await import('node:fs/promises')
await stat(output).then(() => {throw Error('Use a new capture filename')},e=>{if(e.code!=='ENOENT') throw e})
const here = import.meta.dirname
const vendorPin='58d1e7552c6789a8e4d400d1ca2d18c3018ae8555f4569f93fa601358b3863f2'
assert.equal(sha256(await readFile(join(here,'vendor/mock.ts'))),vendorPin,'mock source mismatch')
// A deep checkout can put the host's private LOCALAPPDATA under a long path on Windows.
const temp = resolve(tmpdir())
const workRoot = temp.length < here.length ? temp : here
const work = await mkdtemp(join(workRoot, '.run-'))
const fakeKey = 'offline-example-only'
const marker = 'END_OF_SCRIPT'
const isJs = /\.m?js$/.test(cli)
const fixedEnvironment = {}
for (const k of ['SystemRoot','windir','ComSpec','PATHEXT','OS','ProgramFiles','ProgramFiles(x86)',
                  'PROCESSOR_ARCHITECTURE','NUMBER_OF_PROCESSORS']) {
  if (process.env[k]) fixedEnvironment[k] = process.env[k]
}
function environment(home, url = 'http://127.0.0.1:1/v1') {
  return {...fixedEnvironment, HOME:home, USERPROFILE:home, TEMP:home, TMP:home, TMPDIR:home,
    APPDATA:join(home,'Roaming'), LOCALAPPDATA:join(home,'Local'),
    GIT_CONFIG_NOSYSTEM:'1', GIT_CONFIG_GLOBAL:'NUL', GIT_TERMINAL_PROMPT:'0', GIT_OPTIONAL_LOCKS:'0',
    PATH:[dirname(python),dirname(process.execPath),process.env.PATH].join(';'),
    DSH_HOME:join(home,'dsh'), DSH_AGENTS_HOME:join(home,'agents'), DSH_TELEMETRY_DISABLED:'1',
    DO_NOT_TRACK:'1', OTEL_SDK_DISABLED:'true', NO_COLOR:'1', POWERSHELL_TELEMETRY_OPTOUT:'1', POWERSHELL_UPDATECHECK:'Off', DOTNET_CLI_TELEMETRY_OPTOUT:'1',
    DEEPSEEK_API_KEY:fakeKey, DEEPSEEK_BASE_URL:url, PYTHONUTF8:'1',
    PYTHONNOUSERSITE:'1', PYTHONDONTWRITEBYTECODE:'1'}
}
function git(base, ...argv) {
  return execFileSync('git',['-C',base,...argv],{cwd:work,env:environment(work),windowsHide:true})
}
async function invoke(bin, args, cwd, env) {
  const options = {cwd,env,encoding:'utf8',windowsHide:true,timeout:120000,maxBuffer:3*1024*1024}
  try { return {...await run(bin,args,options), code:0} }
  catch (e) {
    if (!Number.isInteger(e.code) || e.killed || e.signal) throw Error('No normal process exit')
    return {stdout:e.stdout,stderr:e.stderr,code:e.code}
  }
}
function launch(args, cwd, env) {
  return invoke(isJs ? process.execPath : cli, isJs ? [cli,...args] : args, cwd, env)
}
// Read pinned public blobs, ignoring the checkout's working files.
async function copyCiteDemo(dir) {
  const files = git(cite,'ls-tree','-r','--name-only',CITE,'--',
    'scripts/check_run.py','examples/visa-free-china-2026','LICENSE').toString().trim().split('\n')
  for (const file of files) {
    assert(/^(scripts\/check_run\.py|LICENSE|examples\/visa-free-china-2026\/(?:tracks\/|verdicts\/)?[a-zA-Z0-9_-]+\.md)$/.test(file))
    const target = join(dir,file)
    await mkdir(dirname(target),{recursive:true})
    await writeFile(target,git(cite,'show',CITE+':'+file))
  }
}
const nativeSuffix='; $n=$LASTEXITCODE; Write-Output "[native-exit=$n]"; exit $n'
const silent = id => id==='maxTokens' || id==='noTool'

async function prepare(id,cwd,baseline) {
  if (id==='discovery') return {task:'Show the available examples. Do not use any tools.'}
  if (id==='control') return {task:'Run the fixed output-only control.',command:'Write-Output CONTROL_ONLY'}
  assert(CASES.includes(id))
  const fixture=silent(id) ? 'B' : id
  const citeDemo=fixture.startsWith('T')
  const target=/^[ABCD]/.test(fixture) ? fixture[0] : fixture
  const argv=['-I','-B','-X','utf8',...(citeDemo
     ? ['scripts/check_run.py','--demo','--claim',fixture]
     : ['-m','tripverify.cli','verify',target+'.json','--format','json'])]
  const command=['python.exe',...argv].join(' ')+nativeSuffix
  const task='/verify-results Run only this one approved local check in a fresh pwsh process: '+command
  let input
  if (citeDemo) {
    await cp(join(work,'demo'),cwd,{recursive:true})
    input=digest([CITE,fixture])
  } else {
    const to=join(cwd,target+'.json')
    await copyFile(join(here,'project',fixture+'.json'),to)
    input=digest(JSON.parse(await readFile(to,'utf8')))
  }
  // Baseline and headless receive distinct copies. Only fixed argv above is passed to Python.
  const check=await mkdtemp(join(work,'independent-'))
  await cp(cwd,check,{recursive:true})
  const direct=await invoke(python,argv,check,environment(baseline))
  const record={id,input,directExit:direct.code,evidence:extract(fixture,direct)}
  return {task,command,direct,record}
}

function project(cliResult, requests, cwd) {
  const events=[]
  let badLines=0
  for (const line of cliResult.stdout.split(/\r?\n/).filter(x=>x.trim())) {
    try {
      const event=JSON.parse(line)
      if (typeof event?.type==='string') events.push(event)
      else badLines++
    } catch { badLines++ }
  }
  const select=t=>events.filter(e=>e.type===t)
  const sessions=select('session'), finals=select('final'), calls=select('tool_call'), results=select('tool_result')
  const first=JSON.stringify(requests[0]?.body??{})
  const final=finals[0], session=sessions[0], call=calls[0], result=results.find(r=>r.callId===call?.callId)
  const text=typeof result?.result==='string' ? normalize(result.result) : ''
  const meta={dshExit:cliResult.code, finalCount:finals.length, finalReason:final?.reason?.kind??null,
    finalMarker:final?.text===marker,lastEventIsFinal:events.at(-1)?.type==='final',
    sameSession:sessions.length===1 && !!session.sessionId && session.sessionId===final?.sessionId
      && typeof session.cwd==='string' && resolve(session.cwd)===cwd && events[0]===session,
    badLines,errors:select('error').length, requests:requests.length,
    catalog:first.includes('OFFLINE_CARD_V3') && first.includes('verify-results'),
    injected:first.includes('<skill_content name=\\"verify-results\\">') &&
      first.includes('<skill_instructions>') && first.includes('LOCAL_VERDICT_CARD_V3'),
    callCount:calls.length,returnCount:results.length,
    truncated:result?.truncated===true, otherCut:events.some(e=>e!==result && !!e.truncated),
    interrupted:/\[output truncated|\[timed out after|\[killed by signal|\[stopped:|\[still running after/.test(text)}
  const ordered=!!result && events.indexOf(call)<events.indexOf(result) && events.indexOf(result)<events.indexOf(final)
  return {meta,call,result,text,ordered}
}

async function sample(id,startMockLlmServer,shell) {
  const home=await mkdtemp(join(work,'host-')), cwd=await mkdtemp(join(work,'case-'))
  const baseline=await mkdtemp(join(work,'base-'))
  const {task,command,direct,record}=await prepare(id,cwd,baseline)
  if (directOnly) return record
  await mkdir(join(cwd,'.git'))
  const dest=join(cwd,'.dsh/skills/verify-results')
  await mkdir(dest,{recursive:true})
  await copyFile(join(here,'project/.dsh/skills/verify-results/SKILL.md'),join(dest,'SKILL.md'))
  const sequence=!command || id==='noTool' ? ['success'] : id==='maxTokens' ?
    ['max_tokens','success'] : ['tool_call_success','success']
  const server=await startMockLlmServer({host:'127.0.0.1',port:0,apiKey:fakeKey,
    sequence,repeatLast:true,toolName:'pwsh',
    toolArguments:JSON.stringify({command,description:'Run a single offline example.'}),successText:marker})
  try {
    const url=new URL('/v1',server.baseURL)
    assert.equal(url.hostname,'127.0.0.1')
    const response=await launch(['--profile','headless','--permission-mode','read-only',
      '--approval-policy','never','--json',task],cwd,environment(home,url.href))
    const {meta,call,result,text,ordered}=project(response,server.requests,cwd)
    const base={id,...meta,...record}
    if (id==='discovery' || silent(id)) return base
    const observed=text==='CONTROL_ONLY' ? 'clean' :
      text==='CONTROL_ONLY\n[stderr]\n'+warning ? 'two_type_errors' : 'unknown'
    const expected=id==='control' ? text : rendered(direct,shell)
    const echoes=[], conflicts=[]
    for (const request of server.requests) {
      const state=echoState(request.body,call,expected)
      if (state==='exact') echoes.push(request.attempt)
      if (state==='conflict') conflicts.push(request.attempt)
    }
    const common={...base,callId:call?.callId??null,resultId:result?.callId??null,
      tool:call?.tool??null, commandMatched:call?.input?.command===command,
      ordered,toolStatus:result?.status??null,toolError:!!result?.error,echoes,conflicts}
    if (id==='control') return {...common,shell:observed}
    const codes=[...text.matchAll(/^\[native-exit=(-?\d+)\]$/gm)]
    const exit=text.match(/\[exit code: (-?\d+)\]$/)
    return {...common,nativeExit:codes.length===1 ? Number(codes[0][1]) : null,
      pwshExitMarker:exit ? Number(exit[1]) : null,shell,exactOutput:text===expected,
      rawBytes:Buffer.byteLength(result?.result??''),prefixMatched:!!text && !!expected && expected.startsWith(text),
      projectedBytes:Buffer.byteLength(text),expectedBytes:expected ? Buffer.byteLength(expected) : null}
  } finally { await server.close() }
}

try {
  const {startMockLlmServer}=await import('./vendor/mock.ts')
  const env=environment(work)
  let runtime=null
  if (!directOnly) {
    const version=await launch(['--version'],work,env)
    assert.equal(version.code,0,'DSH --version failed')
    runtime=version.stdout.trim()
    assert(['0.3.0-rc.2','0.3.0-rc.4'].includes(runtime),'Use a tested DSH runtime')
  }
  const info=await invoke(python,['-I','-B','-c','import sys,platform,importlib.metadata as m;assert sys.version_info>=(3,12);print(platform.python_version(),m.version("tripverify"),m.version("pydantic"))'],work,env)
  assert.equal(info.code,0,'Python 3.12+ with TripVerify required')
  const [py,tripverify,pydantic]=info.stdout.trim().split(' ')
  assert.equal(tripverify,'0.3.0')
  if (!quick) await copyCiteDemo(join(work,'demo'))
  const discovery=directOnly ? null : await sample('discovery',startMockLlmServer)
  const control=directOnly ? null : await sample('control',startMockLlmServer)
  if (control) console.error('Catalog',discovery.catalog,'pwsh control',control.shell)
  const results=[]
  for (const id of quick ? ['B','long','noTool','maxTokens'] : CASES) {
    if (directOnly && silent(id)) continue
    const row=await sample(id,startMockLlmServer,control?.shell)
    results.push(row)
    console.error(id,JSON.stringify({direct:row.directExit,host:row.dshExit,reason:row.finalReason,tool:row.toolStatus,
      native:row.nativeExit,returned:row.echoes,exact:row.exactOutput,cut:row.truncated,kind:row.evidence?.kind}))
  }
  const data={format:4,source:SOURCE,citeRef:CITE,runtime,node:process.version,os:process.platform,
    python:py,tripverify,pydantic,mode,discovery,control,results}
  await writeFile(output,JSON.stringify(data,null,2)+'\n',{flag:'wx'})
  if (!quick) {
    const score=await invoke(python,['-I','-B','-X','utf8',join(here,'score.py'),output],work,env)
    process.stdout.write(score.stdout)
    if (score.stderr) process.stderr.write(score.stderr)
    if (score.code) console.error('Review the capture with score.py. No business approval inferred.')
    process.exitCode=score.code
  } else console.log('Control subset only. Re-run with --all to score.')
} finally {
  if (dirname(resolve(work))===workRoot && /^\.run-[a-zA-Z0-9]+$/.test(basename(work)))
    await rm(work,{recursive:true,force:true,maxRetries:5,retryDelay:500})
}
