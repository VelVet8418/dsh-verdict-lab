// Windows headless Skill discovery. No external npm dependencies for the harness.
// Use a public DSH checkout for the pinned mock plus an installed DSH CLI.
// Never run this against an existing user workspace: all fixtures are made below this script.
import {execFile,execFileSync} from 'node:child_process'
import {promisify} from 'node:util'
import {join,dirname,resolve,basename} from 'node:path'
import {mkdtemp,mkdir,writeFile,rm} from 'node:fs/promises'
import {existsSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const source='9e7a0955611d0ce6ad198b8b750cbb90ee1d120b'
const [repo,cli,out]=process.argv.slice(2).map(x=>resolve(x))
assert(repo && cli && out && process.platform==='win32', 'node check-skills.mjs SOURCE_GIT DSH_BIN_JS NEW_RESULTS_JSON (Windows)')
assert(!existsSync(out),'Choose a new results file')
const here=import.meta.dirname
for(let dir=here;;dir=dirname(dir)){
  assert(!existsSync(join(dir,'.git')),'Place this script outside Git worktrees for the no-Git control')
  if(dir===dirname(dir))break
}
const mode=process.argv[5]??'all'
assert(['all','quick'].includes(mode),'Expected all or quick')
const work=await mkdtemp(join(here,'.skill-'))
const fixed={}
for(const k of ['SystemRoot','windir','ComSpec','PATHEXT','OS','ProgramFiles','ProgramFiles(x86)','PROCESSOR_ARCHITECTURE','NUMBER_OF_PROCESSORS'])if(process.env[k])fixed[k]=process.env[k]
const key='loopback-only', marker='END_OF_TEST'
function env(home,base='http://127.0.0.1:1/v1'){
  return {...fixed,PATH:dirname(process.execPath)+';'+process.env.PATH,
    TEMP:home,TMP:home,TMPDIR:home,HOME:home,USERPROFILE:home,APPDATA:join(home,'app'),LOCALAPPDATA:join(home,'local'),
    DSH_HOME:join(home,'dsh'),DSH_AGENTS_HOME:join(home,'agents'),DSH_TELEMETRY_DISABLED:'1',DO_NOT_TRACK:'1',
    GIT_CONFIG_NOSYSTEM:'1',GIT_CONFIG_GLOBAL:'NUL',GIT_OPTIONAL_LOCKS:'0',GIT_TERMINAL_PROMPT:'0',
    POWERSHELL_TELEMETRY_OPTOUT:'1',DOTNET_CLI_TELEMETRY_OPTOUT:'1',NO_COLOR:'1',
    DEEPSEEK_API_KEY:key,DEEPSEEK_BASE_URL:base}
}
function git(cwd,...args){
  return execFileSync('git',args,{cwd,env:env(work),windowsHide:true,encoding:'utf8'})
}
async function launch(cwd,home,base,...args){
  return promisify(execFile)(process.execPath,[cli,...args],{cwd,env:env(home,base),windowsHide:true,timeout:180000,maxBuffer:2**22})
}
const slash=names=>names.map(name=>'/'+name).join(' ')
const roots=['pd','pa','ud','ua']
const duo=['dsh','agents']
const sites=['top','mid','leaf']
function fixture(at,name,tag,options={}){return {at,name,tag,...options}}
const byLocation=sites.flatMap((site,i)=>duo.map((kind,j)=>fixture(site+j,site+'-'+kind,site.toUpperCase()+j)))
const withHome=[...byLocation,fixture('ud','home-dsh','UD'),fixture('ua','home-agents','UA')]
const whereTask=slash(withHome.map(f=>f.name))
// Use different names at different levels: a duplicate name alone cannot prove a root was skipped.
const where=(id,gits,depth,chosen)=>({id,gits,depth,files:withHome,task:whereTask,
  catalog:[chosen+'0',chosen+'1','UD','UA'],body:[chosen+'0',chosen+'1','UD','UA']})
// Ladder: each name starts one directory lower in the precedence order.
// Also put model-hidden and user-hidden project cards above ordinary user cards.
const rankFiles=roots.flatMap((at,i)=>roots.slice(0,i+1).map(start=>fixture(at,'from-'+start,(start+at).toUpperCase())))
rankFiles.push(fixture('pd','local-manual','HIGHA',{manual:true}),fixture('ud','local-manual','LOWA'),
  fixture('pd','local-model','HIGHB',{model:true}),fixture('ud','local-model','LOWB'))
const winners=roots.map(x=>(x+x).toUpperCase())
const layouts=[fixture('pd','folder-demo','DIR'),fixture('pd','flat-demo','FLAT',{flat:true}),
 fixture('pa','other-flat','OTHERFLAT',{flat:true}),fixture('pd','missing-demo','MISSING',{missing:true}),
 fixture('pd','group-demo','GROUP',{group:true}),fixture('pa','other-demo','OTHER',{group:true})]
const flags=[fixture('pd','allow-demo','BOTH'),fixture('pd','manual-demo','USER',{manual:true}),
 fixture('pd','model-demo','MODEL',{model:true}),fixture('pd','off-demo','OFF',{manual:true,model:true})]
const catalog=['BOTH','MODEL']
const cases=[
 where('git-root',[0],0,'TOP'),where('git-child',[0],2,'TOP'),
 where('nested-git',[0,1],2,'MID'),where('no-git',[],2,'LEAF'),
 {id:'rank',files:rankFiles,task:slash([...roots.map(x=>'from-'+x),'local-manual','local-model']),catalog:[...winners,'HIGHB'],body:[...winners,'HIGHA']},
 {id:'layout',files:layouts,task:slash(layouts.map(f=>f.name)),catalog:['DIR','FLAT','OTHERFLAT'],body:['DIR','FLAT','OTHERFLAT']},
 {id:'plain',files:flags,task:'请介绍 allow-demo 的用途',catalog,body:[]},
 {id:'explicit',files:flags,task:slash(flags.map(f=>f.name)),catalog,body:['BOTH','USER']},
 {id:'boundary',files:flags,task:'请用 /manual-demo 核验 /manual-demo',catalog,body:['USER']},
 {id:'punctuation',files:flags,task:'请用 /manual-demo，核验 /allow-demo/refs',catalog,body:[]},
 {id:'model-read',files:flags,task:'Read model-demo',catalog,body:[],tool:'model-demo',loaded:'MODEL'},
 {id:'model-denied',files:flags,task:'Read manual-demo',catalog,body:[],tool:'manual-demo',loaded:null},
]
function textBlocks(body){
 return body.messages.filter(m=>m.role==='user').flatMap(m=>typeof m.content==='string'?[m.content]:
    m.content.filter(c=>c.type==='text').map(c=>c.text))
}
async function sample(test,startMockLlmServer){
 const {id,files,task,tool}=test
 const base=await mkdtemp(join(work,'w-')),home=join(base,'home')
 await mkdir(home)
 const dirs=[join(base,'repo'),join(base,'repo/lab'),join(base,'repo/lab/src')]
 await mkdir(dirs[2],{recursive:true})
 for(const i of test.gits??[0])git(dirs[i],'init','-q')
 const cwd=dirs[test.depth??0],map={ud:env(home).DSH_HOME,ua:env(home).DSH_AGENTS_HOME}
 sites.forEach((site,i)=>duo.forEach((kind,j)=>map[site+j]=join(dirs[i],'.'+kind)))
 map.pd=map.top0
 map.pa=map.top1
 for(const f of files){
   const dir=join(map[f.at],'skills',f.group?'category':'',f.flat?'':f.name)
   await mkdir(dir,{recursive:true})
   const path=join(dir,f.flat?f.name+'.md':'SKILL.md')
   const md=['---','name: '+f.name,...f.missing?[]:['description: PROBE_DESC_'+f.tag],
     ...f.manual?['disable-model-invocation: true']:[],...f.model?['user-invocable: false']:[],
     '---','','PROBE_BODY_'+f.tag,''].join('\n')
   await writeFile(path,md,{flag:'wx'})
 }
 const server=await startMockLlmServer({host:'127.0.0.1',port:0,apiKey:key,sequence:tool?['tool_call_success','success']:['success'],
   toolName:'skill',toolArguments:JSON.stringify({name:tool}),successText:marker,repeatLast:true})
 try{
   const url=new URL('/v1',server.baseURL)
   assert.equal(url.hostname,'127.0.0.1')
   const run=await launch(cwd,home,url.href,'--profile','headless','--permission-mode','read-only','--approval-policy','never','--json',task)
   const events=run.stdout.trim().split(/\r?\n/).map(s=>JSON.parse(s))
   const typed=t=>events.filter(e=>e.type===t)
   const first=textBlocks(server.requests[0].body)
   const session=typed('session')[0], final=typed('final')[0],call=typed('tool_call')[0],result=typed('tool_result')[0]
   assert.equal(typed('session').length,1)
   assert.equal(typed('final').length,1)
   assert(session.sessionId && session.sessionId===final.sessionId && resolve(session.cwd)===cwd)
   assert.equal(events.at(-1).type,'final')
   assert.equal(final.text,marker)
   assert(first.some(text=>text.includes(task)),'Prompt not found in first Messages request')

   const names=tags=>tags.map(tag=>files.find(f=>f.tag===tag)?.name)
   const seen=(text,type)=>Array.from(text.matchAll(new RegExp('PROBE_'+type+'_([A-Z0-9]+)','g')),m=>m[1])
   const summaries=first.flatMap(text=>Array.from(text.matchAll(/<available_skills>([\s\S]*?)<\/available_skills>/g),m=>m[1]))
   assert.equal(summaries.length,1,'Missing or duplicated first catalog')
   const instructions=first.flatMap(text=>Array.from(text.matchAll(/<skill_content name="([^"]+)">([\s\S]*?)<\/skill_content>/g),m=>[m[1],m[2]]))
   const catalog=seen(summaries.join('\n'),'DESC').sort(),body=seen(first.join('\n'),'BODY')
   const catalogIndex=first.findIndex(t=>t.includes('<available_skills>'))
   assert(first.every((t,i)=>!t.includes('PROBE_BODY_') || i>catalogIndex),'Expected body after catalog')
   for(const [name,instruction] of instructions){
      const tags=seen(instruction,'BODY')
      if(tags.length)assert(tags.length===1 && name===names(tags)[0] && instruction.includes('<skill_instructions>'))
   }
   for(const tag of catalog)assert(summaries.some(s=>s.includes('\x60'+names([tag])[0]+'\x60: PROBE_DESC_'+tag)))
   const shown=Array.from(summaries[0].matchAll(/^- \x60([a-z0-9-]+)\x60:/gm),m=>m[1])
     .filter(name=>files.some(file=>file.name===name)).sort()
   assert.deepEqual(shown,names(catalog).sort())
   assert.deepEqual(instructions.map(i=>i[0]).filter(name=>files.some(f=>f.name===name)),names(body))
   assert.deepEqual(seen(first.join('\n'),'DESC').sort(),catalog)
   assert.deepEqual(seen(instructions.flat().join('\n'),'BODY'),body)
   assert.equal(typed('tool_call').length,tool?1:0)
   assert.equal(typed('tool_result').length,tool?1:0)
   const row={id,catalog,body}

   if(tool){
     assert(call.tool==='skill' && call.input.name===tool && !!call.callId)
     assert(result.callId===call.callId && events.indexOf(call)<events.indexOf(result))
     // Session titles can generate their own request. Match the tool result by ID.
     const echoed=server.requests.slice(1).flatMap(r=>r.body.messages)
       .flatMap(m=>Array.isArray(m.content)?m.content:[])
       .filter(b=>b.type==='tool_result' && b.tool_use_id===call.callId)
     assert.equal(echoed.length,1)
     const block=echoed[0]
     const text=typeof block.content==='string'?block.content:block.content.map(x=>x.text).join('')
     const clean=t=>t.replaceAll('\r\n','\n').trim()
     assert(clean(text)===clean(result.result),'Headless and model tool results differ')
     assert.equal(!!block.is_error,!!result.error)
     row.tool=tool
     row.status=result.status
     row.error=result.error?.code??null
     row.returned=seen(text,'BODY')
     row.echo=true
     if(test.loaded){
       assert.equal(result.status,'completed')
       assert(!result.error && text.includes('<skill_content name="'+tool+'">') && text.includes('<skill_instructions>'))
       assert.deepEqual(row.returned,[test.loaded])
     }else{
       assert.equal(result.status,'error')
       assert.equal(result.error?.code,'SKILL_NOT_MODEL_INVOCABLE')
       assert.deepEqual(row.returned,[])
     }
   }
   const ok=JSON.stringify(catalog)===JSON.stringify([...test.catalog].sort()) && JSON.stringify(body)===JSON.stringify(test.body)
   if(!ok){row.expected={catalog:[...test.catalog].sort(),body:test.body}}
   return {...row,ok}
 } finally {await server.close()}
}
try {
 const file=join(work,'mock.ts')
 await writeFile(file,git(repo,'show',source+':packages/test-support/llm-mock-server/src/index.ts'))
 const {startMockLlmServer}=await import(pathToFileURL(file))
 const runtime=(await launch(work,work,undefined,'--version')).stdout.trim()
 assert.equal(runtime,'0.3.0-rc.4','This benchmark is pinned to DSH 0.3.0-rc.4')
 const selected=mode==='all'?cases:cases.filter(test=>['git-child','no-git'].includes(test.id))
 const rows=[]
 for(const test of selected){
   let row
   try{row=await sample(test,startMockLlmServer)}
   catch(e){
     // Keep output compact. Never write CLI messages, authentication data or local paths.
     const line=e.stack?.match(/check-skills\.mjs:(\d+):/)?.[1]
     const failure=e.killed?'timeout':e.name==='AssertionError'?'assertion':Number.isInteger(e.code)?'cli_exit_'+e.code:'runtime'
     row={id:test.id,ok:false,failure,line:Number(line)||null}
   }
   rows.push(row)
   console.log(JSON.stringify(row))
 }
 const passed=rows.filter(r=>r.ok).length
 const data={source,runtime,node:process.version,os:process.platform,profile:'headless',transport:'loopback mock',mode,passed,total:rows.length,rows}
 const json=JSON.stringify(data,null,2).replace(/\[\n +("[A-Z0-9]+"(?:,\n +"[A-Z0-9]+")*)\n +\]/g,(_,s)=>'['+s.replace(/,\n +/g,', ')+']')
 await writeFile(out,json+'\n',{flag:'wx'})
 console.log(passed+'/'+rows.length+' passed')
 if(passed!==rows.length)process.exitCode=1
} finally {
 if(dirname(work)===here && /^\.skill-[a-zA-Z0-9]+$/.test(basename(work)))await rm(work,{recursive:true,force:true,maxRetries:5})
}
