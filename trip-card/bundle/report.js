/** Only these packaged inputs are reachable from a tool call. */
export const plans = ['A', 'B', 'C', 'D', 'invalid']
export const checks = ['budget_total', 'temporal_consistency', 'transit_feasibility']
export const states = ['SATISFIED', 'VIOLATED', 'UNDECIDABLE', 'NOT_APPLICABLE', 'ERROR']

/** Keep the native exit separate from both DSH completion and individual verdicts. */
export function summarize(plan, exit, stdout) {
  const unknown = {plan, exit, kind: 'unknown', report: null}
  if (exit === 64 && !stdout.trim()) return {...unknown, kind: 'usage_error'}
  if (exit !== 0 && exit !== 1) return unknown
  let data
  try { data = JSON.parse(stdout) }
  catch (error) {
    if (error instanceof SyntaxError) return unknown
    throw error
  }
  if (data?.plan_id !== plan || data.exit_code !== exit || data.aggregation?.run_valid !== true ||
      data.adapter !== 'canonical' || data.semantics_version !== 'semantics-v1.1' ||
      !Array.isArray(data.lost_fields) || data.lost_fields.length || !Array.isArray(data.verdicts)) return unknown
  const byId = new Map()
  for (const row of data.verdicts) {
    if (!row?.constraint_id || typeof row.constraint_id !== 'string' || byId.has(row.constraint_id) ||
        !states.includes(row.state) || row.state === 'ERROR') return unknown
    byId.set(row.constraint_id, row.state)
  }
  const required = [...checks, 'budget_conformance', 'logical_consistency', 'opening_hours']
  if (!required.every(id => byId.has(id)) || data.verdicts.some(row => row.state === 'VIOLATED') !== (exit === 1)) return unknown
  const report = Object.fromEntries(checks.map(id => [id, byId.get(id)]))
  return {plan, exit, kind: 'report', report}
}
