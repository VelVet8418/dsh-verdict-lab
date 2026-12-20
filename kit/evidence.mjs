/** Public fixture checks. The hashes lock these exact inputs and reports, not the truth of other runs. */
import {createHash} from 'node:crypto'

export const normalize = value => (value ?? '').replaceAll('\r\n','\n').replace(/\n$/, '')
export const sha256 = bytes => createHash('sha256').update(bytes).digest('hex')
function ordered(value) {
  if (Array.isArray(value)) return value.map(ordered)
  if (!value || typeof value !== 'object') return value
  return Object.fromEntries(Object.keys(value).sort().map(key => [key,ordered(value[key])]))
}
export const digest = value => sha256(JSON.stringify(ordered(value)))

export function reportEvidence(report) {
  if (!Array.isArray(report?.verdicts)) return null
  const rows = [...report.verdicts]
  if (rows.some(v => typeof v?.constraint_id !== 'string' || typeof v.state !== 'string'
    || typeof v.evidence?.rationale!=='string' || !v.evidence.rationale.trim())) return null
  const states = Object.fromEntries(rows.map(v => [v.constraint_id,v.state]))
  if (Object.keys(states).length!==rows.length) return null
  const row = key => rows.find(v=>v.constraint_id===key)?.evidence?.source_values
  const budget = row('budget_total')
  const time = row('temporal_consistency')
  if (!budget || !time || !report.aggregation || !report.element_aggregation) return null
  const values = key => budget[key]?.match?.(/^(\d+(?:\.\d+)?) CNY$/)?.[1] ?? null
  // The order of constraints is not the identity of a constraint.
  rows.sort((a,b)=>a.constraint_id<b.constraint_id ? -1 : a.constraint_id>b.constraint_id ? 1 : 0)
  const pin = digest({...report,verdicts:rows})
  return { kind:'trip', plan:report.plan_id, rule:report.ruleset_sha256, reportPin:pin, states,
    runValid:report.aggregation.run_valid, reportExit:report.exit_code, lostFields:report.lost_fields,
    known:values('<known_subtotal>'), limit:values('<limit>'), sources:digest({budget,time}) }
}

export function extract(id,{stdout,stderr,code}) {
  const out=normalize(stdout), err=normalize(stderr)
  if (id.startsWith('T')) {
    const claims = [...out.matchAll(/^(T[1-5]-\d\d) (KILL|FIX|KEEP)$/gm)]
    const ok=/^OK  5 tracks \| 58 claims \| 53 KEEP \| 3 FIX \| 2 KILL\n/.test(out)
      && out.endsWith('Structural checks only. Read the source and the final wording before relying on them.')
      && claims.length===1 && claims[0][1]===id && /^  ledger\.md:\d+$/m.test(out)
      && /^  report\.md: /m.test(out) && err===''
    if (code===0 && ok) return {kind:'ledger',claim:id,verdict:claims[0][2],reportPin:sha256(out)}
    if (code===1 && !out && err==='Check failed: ledger.md: no such claim '+id)
      return {kind:'no_such_claim',claim:id,verdict:null}
    return null
  }
  if (code===64 && !out && err==='tripverify: error: cannot detect the plan format; pass --adapter explicitly (choices: auto, canonical, chinatravel, travelplanner)')
    return {kind:'invalid_input',report:null}
  if (err || !out) return null
  try { return reportEvidence(JSON.parse(out)) } catch { return null }
}

// In one request each ID has exactly one copy. Later requests may repeat the same history.
export function echoState(body, call, expected) {
  if (!Array.isArray(body?.messages) || !call?.callId || !expected) return 'none'
  const parts=body.messages.flatMap((m,index)=>Array.isArray(m?.content) ?
    m.content.map(b=>({index,role:m.role,b})) : [])
  const results=parts.filter(x=>x.b?.type==='tool_result' && x.b.tool_use_id===call.callId)
  const uses=parts.filter(x=>x.b?.type==='tool_use' && x.b.id===call.callId)
  if (!results.length && !uses.length) return 'none'
  if (uses.length!==1 || results.length!==1) return 'conflict'
  const [use]=uses, [result]=results
  if (use.role!=='assistant' || result.role!=='user' || use.index>=result.index ||
      use.b.name!==call.tool || !use.b.input || !call.input || digest(use.b.input)!==digest(call.input) ||
      (result.b.is_error!==undefined && result.b.is_error!==false)) return 'conflict'
  const data=result.b.content
  let text
  if (typeof data==='string') text=data
  else if (Array.isArray(data) && data.every(x=>x?.type==='text' && typeof x.text==='string'))
    text=data.map(x=>x.text).join('')
  else return 'conflict'
  return normalize(text)===expected ? 'exact' : 'conflict'
}

export const warning = Array(2).fill('InvalidOperation: Cannot create type. Only core types are supported in this language mode.').join('\n')
export function rendered(direct, shell) {
  if (!['two_type_errors','clean'].includes(shell) || !direct) return null
  const lines=[normalize(direct.stdout),'[native-exit='+direct.code+']']
  if (shell==='two_type_errors' || direct.stderr) lines.push('[stderr]')
  if (shell==='two_type_errors') lines.push(warning)
  if (direct.stderr) lines.push(normalize(direct.stderr))
  if (direct.code!==0) lines.push('[exit code: '+direct.code+']')
  return lines.filter(Boolean).join('\n')
}
