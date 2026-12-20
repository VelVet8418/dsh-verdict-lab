/** Standalone checks. No DSH process, Python or network required. */
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {checkRun} from './check.mjs'
import {summarize} from './bundle/report.js'

const base = {
  plan_id:'A', adapter:'canonical', semantics_version:'semantics-v1.1', lost_fields:[],
  exit_code:0, aggregation:{run_valid:true},
  verdicts:[
    ['budget_total','UNDECIDABLE'],['temporal_consistency','SATISFIED'],
    ['transit_feasibility','UNDECIDABLE'],['budget_conformance','NOT_APPLICABLE'],
    ['logical_consistency','SATISFIED'],['opening_hours','UNDECIDABLE'],
  ].map(([constraint_id,state])=>({constraint_id,state})),
}
const input = patch=>JSON.stringify({...base,...patch})
const modified = state=>[{...base.verdicts[0],state},...base.verdicts.slice(1)]
assert.equal(summarize('A',0,input({})).report.budget_total,'UNDECIDABLE')
assert.equal(summarize('A',1,input({exit_code:1,verdicts:modified('VIOLATED')})).report.budget_total,'VIOLATED')
assert.deepEqual(summarize('invalid',64,''),{plan:'invalid',exit:64,kind:'usage_error',report:null})
const failures=[
  [null,''], [2,input({exit_code:2})], [19,''], [64,input({})], [1,''], [0,'{'],
  [0,input({exit_code:1})], [1,input({exit_code:1})], [0,input({plan_id:'B'})],
  [0,input({aggregation:{run_valid:false}})], [0,input({lost_fields:['price']})],
  [0,input({verdicts:modified('VIOLATED')})], [0,input({verdicts:modified('ERROR')})],
  [0,input({verdicts:modified('PASS')})], [0,input({verdicts:base.verdicts.slice(1)})],
  [0,input({verdicts:[...base.verdicts,base.verdicts[0]]})],
]
for(const [exit,stdout] of failures) {
  assert.deepEqual(summarize('A',exit,stdout),{plan:'A',exit,kind:'unknown',report:null})
}
console.log('3 expected branches and',failures.length,'unknown controls passed')
const start = {type:'session',sessionId:'one'}
const call = {type:'tool_call',callId:'c1',tool:'trip_card',input:{plan:'A'}}
const result = {type:'tool_result',callId:'c1',status:'completed',result:'{"plan":"A"}'}
const end = {type:'final',sessionId:'one',reason:{kind:'completed'},text:'END_OF_SCRIPT'}
const events = [start,call,result,end]
const tool = {name:'trip_card',input_schema:{required:['plan'],properties:{plan:{enum:['A','B','C','D','invalid']}}}}
const echo = {type:'tool_result',tool_use_id:'c1',is_error:false,content:result.result}
const wire = block => [{body:{tools:[tool]}},{body:{messages:[{role:'user',content:[block]}]}}]
assert.equal(checkRun(events,'A',wire(echo)).value.plan,'A')
const badEvents = [
  [call,result,end], [start,start,call,result,end], [start,call,result],
  [...events,end], [...events,{type:'status'}], [start,call,result,{...end,type:'status'}],
  [start,call,result,{...end,sessionId:'two'}], [start,call,result,{...end,reason:null}],
  [start,call,{...result,callId:'other'},end], [start,result,call,end],
  [start,call,call,result,end], [start,call,result,result,end], [start,call,{...result,truncated:true},end],
]
for (const stream of badEvents) assert.throws(() => checkRun(stream,'A',wire(echo)),assert.AssertionError)
const badEchoes = [{tool_use_id:'c2'}, {content:'{}'}, {is_error:true}]
for (const patch of badEchoes) {
  assert.throws(() => checkRun(events,'A',wire({...echo,...patch})),assert.AssertionError)
}
console.log(badEvents.length + badEchoes.length,'event and echo controls passed')
if (process.argv.includes('--unit')) process.exit(0)
const source = process.argv[2] ?? new URL('results.json',import.meta.url)
const {runs,before,after,addExit,freshSessions} = JSON.parse(readFileSync(source,'utf8'))
assert.deepEqual(before,['@deepseek-ai/dsh-base','@deepseek-ai/dsh-headless'])
assert.deepEqual(after,[...before,'dsh-trip-card'])
assert.equal(addExit,0)
assert.equal(freshSessions,7)
assert.deepEqual(runs.map(r => r.plan),['baseline','A','B','C','D','invalid','Z'])
for (const r of runs) {
  assert.equal(r.hostExit,0)
  assert.equal(r.finals,1)
  assert.equal(r.sameSession,true)
  assert.equal(r.listed,r.plan !== 'baseline')
  if (r.listed) {
    assert(r.callId?.trim())
    assert.equal(r.echoed,true)
  }
}
assert.equal(runs[6].status,'error')
assert.equal(runs[6].error,'ToolArgsError')
const examples = runs.slice(1,6)
for (const r of examples) {
  assert.equal(r.status,'completed')
  assert.equal(r.directMatch,true)
  assert.equal(r.exit,r.directExit)
}
assert.deepEqual(examples.map(r=>[r.exit,r.kind,r.report?.budget_total,r.report?.temporal_consistency,r.report?.transit_feasibility]),[
  [0,'report','UNDECIDABLE','SATISFIED','UNDECIDABLE'],
  [1,'report','VIOLATED','SATISFIED','UNDECIDABLE'],
  [0,'report','SATISFIED','SATISFIED','UNDECIDABLE'],
  [1,'report','UNDECIDABLE','VIOLATED','UNDECIDABLE'],
  [64,'usage_error',undefined,undefined,undefined],
])
assert.equal(examples[4].report,null)
console.log('5 recorded examples and 2 host controls matched')
