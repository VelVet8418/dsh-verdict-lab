// Node 24.22.3, offline. Arguments: npm node_modules and optional upstream checkout.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { registerHooks, stripTypeScriptTypes } from 'node:module'
import { createHash } from 'node:crypto'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
const [modules, upstream] = process.argv.slice(2).filter(x=>x!=='--measure')
if(!modules)throw new Error('Usage: node test.mjs <npm node_modules> [upstream checkout] [--measure]')
const url = path => pathToFileURL(resolve(path)).href
const read = f => readFileSync(f,'utf8').replaceAll('\r\n','\n')
const sha = x => createHash('sha256').update(x).digest('hex')
function patch(text,name,a,b) {
  assert.equal(sha(text),a)
  const lines=read(new URL(name,import.meta.url)).trimEnd().split('\n').slice(4)
  const chunk=ignore=>lines.filter(x=>!x.startsWith(ignore)).map(x=>x.slice(1)).join('\n')
  const before=chunk('+'), after=chunk('-')
  assert.equal(text.split(before).length,2)
  const changed=text.replace(before,()=>after)
  assert.equal(sha(changed),b)
  return changed
}
const root=resolve(modules,'@deepseek-ai')
const entry=url(resolve(root,'dsh-session-format-v3-to-v4/lib/index.js'))
const {SessionFormatEventCollector}=await import(url(resolve(root,'dsh-session-format/lib/index.js')))
const impl=[await import(entry)]
const sources=new Map()
sources.set(entry+'?changed',patch(read(new URL(entry)),'runtime.patch',
  '9e643199d522a4fb729fe512fe60216c49cc9066ac7829590ddf27d2264e4817',
  '80dccc5010aaf2b8ac3b1e70e3b5a328ba0d85a12892f3c60f5ebf74e3f866bb'))
if(upstream){
  const ts=resolve(upstream,'packages/session/session-format-v3-to-v4/src')
  const original=read(resolve(ts,'codec.ts'))
  sources.set(entry+'?stockts',original)
  sources.set(entry+'?patchedts',patch(original,'admission.patch',
    '8364a18a64f8026293043c5627ac36d72d791a84f5cd4fe925aa245f11834488',
    '49ddf94f9e1b1e8c12f01ed643cd25f5c472bfdd111c4fbc276e91eec5ebebd6'))
  for(const file of ['developer','facts','fork-result','message-sources','relationships','retired-syntax','system-message','tool-role','validation','references','extension-identities','sources','content']){
    sources.set(new URL(file+'.ts',entry).href,read(resolve(ts,file+'.ts')))
  }
}
const hook=registerHooks({
  resolve(spec,ctx,next){
    if(spec.startsWith('./')&&ctx.parentURL&&sources.has(ctx.parentURL)){
      const target=new URL(spec,ctx.parentURL).href
      if(sources.has(target))return {url:target,shortCircuit:true}
    }
    return next(spec,ctx)
  },
  load(id,ctx,next){
    if(!sources.has(id))return next(id,ctx)
    const text=sources.get(id)
    return {format:'module',source:id.endsWith('?changed')?text:stripTypeScriptTypes(text,{mode:'transform'}),shortCircuit:true}
  }
})
for(const key of sources.keys())if(key.includes('?'))impl.push(await import(key))
hook.deregister()
assert.equal(impl.length,upstream?4:2)
assert.equal(new Set(impl.map(m=>m.assertV4RowAdmission)).size,impl.length)
const header={version:4,id:'test',isSeeded:false,createdAt:1,delegationDepth:0}
const physical={type:'session',...header}
const schedule='llm/retry', start='llm/retry-started'
const data={turn:1,step:1,provider:'p',retry:1,retryId:'id',policyKey:'k'}
const row=(type,payload=data,seq=0)=>({type,data:payload,time:1,seq})
const types=new Set([schedule,start,'developer/message','turn/start','step/start','request/header','step/end','turn/end'])
const counts={passed:0,refused:0}
function outcome(m,input,run){
  const copy=structuredClone(input)
  const output=new SessionFormatEventCollector()
  let result
  try{result={value:run(m.releasedV4SessionFormatCodec,copy,output,m)}}
  catch(e){result={error:[e.constructor.name,e.name,e.message,e.cause?.name,e.cause?.message]}}
  assert.deepEqual(copy,input)
  return {...result,events:output.values}
}
function diff(input,run){
  const baseline=outcome(impl[0],input,run)
  for(const m of impl.slice(1))assert.deepEqual(outcome(m,input,run),baseline)
  counts[baseline.error?'refused':'passed']++
  return baseline
}
const decode=mode=>(c,rows,out)=>{
  const d=c.createDecoder(physical,mode)
  for(const x of rows)d.decodeRow(x,out)
  return d.finish(out)
}
function inspect(x){
  for(const set of [undefined,types])diff(x,(c,v,o,m)=>m.assertV4RowAdmission(v,set))
  diff(x,(c,v)=>c.encodeEvent(v))
  diff([x],decode('strict'))
  diff([null,x],decode('recoverable'))
}
const invalid=[row('request/header',null),row('request/header',{header:null}),row('request/header',{header:{system:''}}),
  row('tool/code-dispatch-start',{}),row('tool/code-dispatch',{})]
for(const bad of invalid){
  const result=diff([null,bad],decode('recoverable'))
  assert.ok(result.error)
}
for(const x of [null,[],false,3,{},...invalid,row('user/message',{content:[{type:'tool-result'}]}),row('developer/message',{}),
  {...row('developer/message',{}),ignorable:true},row('assistant/attempt',{stream:[{type:'chunk',chunk:{type:'block-start',blockType:'tool-removal'}}]}),
  row('system/message',{}),row('tool/result',{}),row('feedback/record',{text:'ok'})])inspect(x)
for(const kind of [schedule,start])for(const seq of [0,1,-1,1.5,Number.MAX_SAFE_INTEGER+1,null,'0',[],{toString:null}]){
  for(const value of [data,null,false,[],{},'x',{...data,stream:[{type:'chunk'}],content:[{type:'tool-result'}]},{...data,retry:-1}])inspect(row(kind,value,seq))
}
const events=[row('turn/start',{turn:1}),row('step/start',{turn:1,step:1}),row('request/header',{header:{config:{provider:'p',model:'m'}},reason:'initial'}),
  row(schedule),row(start),row('step/end',{turn:1,step:1}),row('turn/end',{turn:1,reason:{kind:'completed'}})].map((x,seq)=>({...x,seq}))
const ok=diff(events,(c,x,out)=>decode('strict')(c,x.map(a=>c.encodeEvent(a)),out))
assert.deepEqual(ok.events,events)
assert.equal(ok.value,0)
console.log({implementations:impl.length,counts})
const before=events.slice(0,3)
const attempts=[row(schedule),row(start),row(schedule,{...data,retry:2}),row(start,{...data,retry:2}),
  row(schedule,{...data,retryId:'q',policyKey:'q'}),row(start,{...data,retryId:'q'})]
function lifecycle(rows){
  const ordered=[...before,...rows].map((e,seq)=>({...e,seq}))
  return diff(ordered,(c,x,out,m)=>{
    decode('strict')(c,x,out)
    return (m.assertReleasedV4Relationships??impl[0].assertReleasedV4Relationships)({header,events:out.values,inheritedEventCount:0},types)
  })
}
assert.ok(!lifecycle(attempts.slice(0,2)).error)
assert.match(lifecycle([attempts[1]]).error[2],/no prior/)
assert.match(lifecycle([attempts[0],attempts[1],attempts[1]]).error[2],/repeats/)
assert.match(lifecycle([attempts[0],row(start,{...data,step:2})]).error[2],/coordinates/)
function sequences(xs,depth){
  lifecycle(xs)
  if(depth>0)for(const e of attempts)sequences([...xs,e],depth-1)
}
sequences([],4)
for(const retry of [-1,-0,0.5,null,'','1',2**53])assert.match(lifecycle([attempts[0],row(start,{...data,retry})]).error[2],/retry/)
assert.deepEqual(counts,{passed:636,refused:1741})
console.log({includingLifecycle:counts})
if(process.argv.includes('--measure')){
  // Warm, CPU-only diagnostic. No parsing, decompression, filesystem or host.
  const inputs=Array.from({length:20000},(_,seq)=>row(seq%2?start:schedule,{...data,retry:1+(seq>>1)},seq))
  function timed(m){
    const begin=performance.now()
    for(const x of inputs){ m.assertV4RowAdmission(x,types);m.assertV4RowAdmission(x) }
    return performance.now()-begin
  }
  for(let i=0;i<6;i++){timed(impl[0]);timed(impl[1])}
  const trials=[]
  for(let i=0;i<16;i++){
    const order=i%2?[1,0]:[0,1], pair=[]
    for(const index of order)pair[index]=timed(impl[index])
    trials.push(pair)
  }
  const med=xs=>{const s=xs.toSorted((a,b)=>a-b);return (s[7]+s[8])/2}
  console.log(JSON.stringify({trials,stock:med(trials.map(p=>p[0])),candidate:med(trials.map(p=>p[1])),saved:med(trials.map(([a,b])=>a-b))}))
}
