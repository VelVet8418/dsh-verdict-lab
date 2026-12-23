// Two operations on fixed synthetic files. No shell, user-supplied filenames or arbitrary reads.
import { readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'

const inputs = new Set([
  'fd48406ed71eda575f0097e7cd641fd3e22122811de7550898408444759150d4',
  'e9865159256622d8d78d783912e237de47e5ba42b22f84d30183d6a40f414e0e',
  '70dfd8b0034108ecdd581ea33df7c0d797ff71e0a674b898950c42a87a510a45',
  '14eb20305c6174884484150e84c3cad5424d73f388f570b9afb85269dd40cf2c'
])
const task = '0273ebc56fbaa9c707ea9a7a241d1a2624570336d9135b653e6174c168039156'
const digest = text => createHash('sha256').update(text).digest('hex')
const reply = text => ({ content: [{ type: 'text', text }], details: {} })

export default function register(pi) {
  const systemPrompt = 'Use the two provided tools to complete the test fixture. Do not run code.'
  const log = readFileSync('access.log', 'utf8')
  if (!inputs.has(digest(log))) process.exit(80)
  let requests = 0
  let reads = 0
  let writes = 0
  pi.on('before_agent_start', () => ({ systemPrompt }))
  pi.on('before_provider_request', ({ payload }) => {
    const { messages, model, tools } = payload
    const source = messages?.[1]?.content
    const prompt = typeof source === 'string' ? source : (source?.length === 1 && source[0].text)
    if (++requests > 3 || messages?.[0]?.content !== systemPrompt || messages[1]?.role !== 'user' ||
        !prompt || digest(prompt.replaceAll('\r\n', '\n')) !== task ||
        model !== 'glm-5.3-flash' ||
        /[\\/]Users[\\/]|current working directory|[\\/]Desktop[\\/]/i.test(JSON.stringify(payload)) ||
        tools?.map(t => t.function.name).sort().join(',') !== 'read_access_log,write_report_json') process.exit(78)
    return { ...payload, temperature: 0 }
  })
  pi.registerTool({
    name: 'read_access_log', label: 'Read fixture',
    description: 'Read the complete test file. Returns JSON with a log string.',
    parameters: { type: 'object', properties: {}, additionalProperties: false },
    async execute() {
      if (++reads !== 1 || requests !== 1) throw new Error('One read on the first turn only')
      return reply(JSON.stringify({ log }))
    }
  })
  pi.registerTool({
    name: 'write_report_json', label: 'Write report',
    description: 'Write report.json once. Supply the literal file contents as a string.',
    parameters: { type: 'object', properties: { content: { type: 'string' } }, required: ['content'], additionalProperties: false },
    async execute(_, { content }) {
      if (++writes !== 1 || reads !== 1 || requests !== 2 ||
          typeof content !== 'string' || Buffer.byteLength(content) > 4096) throw new Error('Invalid write')
      writeFileSync('report.json', content, { encoding: 'utf8', flag: 'wx' })
      return reply('File written. Finish now.')
    }
  })
}
