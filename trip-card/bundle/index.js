/** DSH plugin for the five packaged TripVerify exercises. */
import { execFile } from 'node:child_process'
import { join } from 'node:path'
import { promisify } from 'node:util'
import { defineTool } from '@deepseek-ai/dsh-tools'
import { plans, checks, states, summarize } from './report.js'

export const name = 'trip-card'
export const inject = ['tools']
const invoke = promisify(execFile)
const plan = {type: 'string', enum: plans, required: true}
const report = {
  type: 'object', additionalProperties: false,
  properties: Object.fromEntries(checks.map(id => [id, {type: 'string', enum: states, required: true}])),
}
const schema = {
  type: 'object', additionalProperties: false,
  properties: {
    plan,
    exit: {oneOf: [{type: 'integer'}, {type: 'null'}], required: true},
    kind: {type: 'string', enum: ['report', 'usage_error', 'unknown'], required: true},
    report: {oneOf: [report, {type: 'null'}], required: true},
  },
}

export function apply(ctx) {
  ctx.tools.register(defineTool({
    name: 'trip_card',
    description: 'Check one bundled synthetic itinerary. Read each verdict. Exit 0 can include UNDECIDABLE. A null report never establishes feasibility.',
    parameters: {plan},
    output: {schema, render: (_args, value) => [{type: 'text', text: JSON.stringify(value)}]},
    async execute({plan}, {signal}) {
      signal.throwIfAborted()
      const filename = join(import.meta.dirname, 'plans', plan + '.json')
      const args = ['-I', '-B', '-X', 'utf8', '-m', 'tripverify.cli', 'verify', filename, '--format', 'json']
      const env = {}
      for (const key of ['SystemRoot','WINDIR','PATH','TEMP','TMP','HOME','USERPROFILE','DSH_TELEMETRY_DISABLED']) {
        if (process.env[key]) env[key] = process.env[key]
      }
      let result
      try {
        result = await invoke('python.exe', args, {env, signal, windowsHide: true, timeout: 15000, encoding: 'utf8'})
      } catch (error) {
        signal.throwIfAborted()
        const code = !error.killed && Number.isInteger(error.code) ? error.code : null
        return summarize(plan, code, error.stdout ?? '')
      }
      return summarize(plan, 0, result.stdout)
    },
  }))
}
