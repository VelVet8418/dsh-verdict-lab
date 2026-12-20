// Test the projection separately from the saved summaries. All values are synthetic.
import assert from 'node:assert/strict'
import {echoState, extract, rendered, reportEvidence, warning} from './evidence.mjs'
const call={callId:'abc',tool:'pwsh',input:{command:'Write-Output HELLO',description:'fixture'}}
const result={type:'tool_result',tool_use_id:'abc',content:[{type:'text',text:'HELLO\r\n'}]}
const use={type:'tool_use',id:'abc',name:'pwsh',input:call.input}
const body={messages:[{role:'assistant',content:[use]},{role:'user',content:[result]}]}
const classify=b=>echoState(b,call,'HELLO')
assert.equal(classify(body),'exact')
assert.equal(classify({messages:[]}), 'none')
const changes=[
  b=>b.messages.reverse(),
  b=>b.messages.shift(),
  b=>b.messages.pop(),
  b=>b.messages[0].role='user',
  b=>b.messages[1].role='assistant',
  b=>b.messages[0].content.push(use),
  b=>b.messages[1].content.push(result),
  b=>b.messages[1].content.push({...result,content:'DIFFERENT'}),
  b=>b.messages[0].content[0].id='other',
  b=>b.messages[0].content[0].input.command='Write-Output OTHER',
  b=>b.messages[0].content[0].name='read',
  b=>b.messages[1].content[0].is_error=true,
  b=>b.messages[1].content[0].tool_use_id='other',
  b=>b.messages[1].content[0].content[0].text='HEL',
  b=>b.messages[1].content[0].content[0].type='other'
]
for(const change of changes){
  const modified=structuredClone(body)
  change(modified)
  assert.equal(classify(modified),'conflict')
}
const report={plan_id:'X',ruleset_sha256:'fixture',exit_code:0,lost_fields:[],aggregation:{run_valid:true},element_aggregation:{},
  verdicts:['budget_total','temporal_consistency'].map(constraint_id=>({constraint_id,state:'SATISFIED',
    evidence:{rationale:'Synthetic fragment for the parser only.',source_values:{'<limit>':'80 CNY','<known_subtotal>':'3.5 CNY'}}}))}
const expected=reportEvidence(report)
assert.equal(expected.known,'3.5')
assert.deepEqual(reportEvidence({...report,verdicts:[...report.verdicts].reverse()}),expected)
assert.equal(reportEvidence({...report,verdicts:[...report.verdicts,report.verdicts[0]]}),null)
assert.equal(reportEvidence({...report,aggregation:null}),null)
const altered=structuredClone(report)
altered.aggregation.run_valid=false
assert.notEqual(reportEvidence(altered).reportPin,expected.reportPin)
assert.equal(extract('B',{stdout:'{"broken":',stderr:'',code:1}),null)
assert.equal(extract('T1-99',{stdout:'',stderr:'something else',code:1}),null)
assert.equal(rendered({stdout:'DATA\r\n',stderr:'ERROR\n',code:1},'two_type_errors'),
  'DATA\n[native-exit=1]\n[stderr]\n'+warning+'\nERROR\n[exit code: 1]')
console.log('15 echo conflicts rejected. Role, input, order, report fingerprint and stderr checks passed.')
