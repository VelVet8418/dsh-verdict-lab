// Adapted from the 9e7a095 sdk-minimal profile worker. See NOTICE.
import assert from 'node:assert/strict'
import { mkdirSync, writeFileSync, globSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { zstdDecompressSync } from 'node:zlib'
import { createHash } from 'node:crypto'
import { DeepSeekHarness } from './sdk/index.js'

const root = process.cwd()
const home = join(root, 'home')
const cwd = join(root, 'workspace')
const log = join(root, 'sessions')
const patch = join(root, 'profile.patch.yml')
mkdirSync(cwd)
const message = 'export const synthetic = 42;'
const input = ('module 0\n' + (message + '\n').repeat(100)).slice(0, 2048)
writeFileSync(join(cwd, 'synthetic.txt'), input)
writeFileSync(patch, [
  '- id: llm-deepseek', '  disabled: true',
  '- id: sessions', '  config:', '    root: ' + JSON.stringify(log), '    compression: zstd',
  '- insert:',
  '    - id: fs-local', "      name: '@deepseek-ai/dsh-fs-local'",
  '    - id: str-replace-editor', "      name: '@deepseek-ai/dsh-tool-str-replace-editor'",
  '    - id: benchmark-model', '      name: ' + JSON.stringify(join(root, 'model.mjs')), '',
].join('\n'))
const harness = new DeepSeekHarness({
  dshBin: join(root, 'cli/lib/bin.js'), profile: 'sdk-minimal', dshHome: home,
  processCwd: cwd, cwd, env: { ...process.env }, patches: [patch],
  provider: 'bench', model: 'bench', initializeTimeoutMs: 15_000, requestTimeoutMs: 15_000,
})
let closing
const close = () => closing ??= harness.close()
let expired = false
const deadline = setTimeout(() => { expired = true; void close().catch(() => {}) }, 40_000)
let requests = 0
let toolCalls = 0
const turnMs = []
const outputs = new Set()
let booted, turnsDone, end
const start = performance.now()
try {
  await harness.start()
  booted = performance.now()
  let last = booted
  for (let i = 0; i < 100; i++) {
    const result = await harness.run('Read the synthetic file ' + i, { sessionId: 'bench-parent' })
    const messages = result.events.filter(e => e.type === 'assistant/message')
    const reads = result.events.filter(e => e.type === 'tool/result')
    assert.equal(messages.length, 2)
    assert.equal(reads.length, 8)
    for (const e of reads) {
      const value = e.data.message
      assert(!value.isError)
      const text = value.content.find(b => b.type === 'text' && b.text.includes(message))?.text
      assert(text)
      outputs.add(text)
    }
    requests += messages.length
    toolCalls += reads.length
    turnsDone = performance.now()
    turnMs.push(turnsDone - last)
    last = turnsDone
  }
  await close()
  end = performance.now()
  if (expired) throw new Error('profile time limit')
} catch (error) {
  if (expired) console.error('profile time limit')
  throw error
} finally {
  clearTimeout(deadline)
  await close()
}

// Decoding, row validation and hashing are outside the timed interval.
assert.equal(outputs.size, 1)
const [text] = outputs
const numbered = input.split('\n').map((line, i) => String(i + 1).padStart(6, ' ') + '  ' + line).join('\n') + '\n'
assert(text.endsWith(numbered))
const outputHash = createHash('sha256').update(numbered).digest('hex')
const files = globSync('**/session*.jsonl.zstd', { cwd: log }).filter(p => /(^|[\\/])session(\.v\d+)?\.jsonl\.zstd$/.test(p))
assert.equal(files.length, 1)
const bytes = readFileSync(join(log, files[0]))
const body = zstdDecompressSync(bytes).toString('utf8')
assert(body.endsWith('\n'))
const [header, ...events] = body.trimEnd().split('\n').map(line => JSON.parse(line))
assert(header && events.length >= 1800)
assert(events.every((e, i) => e.seq === i))
const records = {}
for (const type of ['tool/call', 'tool/result', 'assistant/message', 'turn/end']) {
  records[type] = events.filter(e => e.type === type).length
}
assert.deepEqual(Object.values(records), [800, 800, 200, 100])
assert(events.filter(e => e.type === 'tool/result').every(e => JSON.stringify(e).includes(JSON.stringify(numbered).slice(1, -1))))
console.log(JSON.stringify({
  totalMs: end - start, bootMs: booted - start, turnsMs: turnsDone - booted, closeMs: end - turnsDone,
  turnMs, requests, toolCalls, outputHash, records, storedBytes: bytes.length, lines: events.length + 1,
}))
