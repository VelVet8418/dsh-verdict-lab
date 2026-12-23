// Compare original and patched npm modules and, optionally, both TypeScript implementations.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { registerHooks, stripTypeScriptTypes } from 'node:module'
import { resolve } from 'node:path'
import { entry, hits, applyPatch } from './register.mjs'

const { assertReleasedV4Relationships: original } = await import(entry + '?original')
const { assertReleasedV4Relationships: patched } = await import(entry)
assert.equal(hits, 1)
assert.notEqual(original, patched)
const validators = [original, patched]
if (process.env.DSH_RETRY_SOURCE) {
  const file = resolve(process.env.DSH_RETRY_SOURCE, 'packages/session/session-format-v3-to-v4/src/relationships.ts')
  const source = readFileSync(file, 'utf8').replaceAll('\r\n', '\n')
  const candidate = applyPatch(source, 'index.patch')
  const hash = text => createHash('sha256').update(text).digest('hex')
  assert.equal(hash(source), '434e44b47f02b67929eae9ddaf529f138234891487a2382de86117c4d269475b')
  assert.equal(hash(candidate), 'f84afbe3539621c3c1c892eed951b6f89a34d2818721a7880fc29e799d8adf90')
  for (const [label, text] of [['stock', source], ['candidate', candidate]]) {
    const address = entry + '?' + label
    const hook = registerHooks({
      load(url, context, next) {
        if (url !== address) return next(url, context)
        return { format: 'module', source: stripTypeScriptTypes(text, { mode: 'transform' }), shortCircuit: true }
      },
    })
    validators.push((await import(address)).assertV4LifecycleRelationships)
    hook.deregister()
  }
}

const row = (type, data) => ({ type, data })
const begin = (turn = 1, provider = 'p') => [
  row('turn/start', { turn }),
  row('step/start', { turn, step: 1 }),
  row('request/header', { header: { config: { provider, model: 'm' } }, reason: 'initial' }),
]
const end = turn => [row('step/end', { turn, step: 1 }), row('turn/end', { turn, reason: { kind: 'completed' } })]
const start = (retry = 1, retryId = 'id', extra = {}) =>
  row('llm/retry-started', { turn: 1, step: 1, retryId, retry, ...extra })
const schedule = (retry = 1, retryId = 'id', extra = {}) =>
  row('llm/retry', { turn: 1, step: 1, provider: 'p', policyKey: 'k', retryId, retry, ...extra })
const one = schedule()
const first = start()
const known = new Set([...begin(), ...end(1), one, first].map(e => e.type))
const counts = { accepted: 0, rejected: 0 }
function check(rows, expected) {
  const artifact = {
    header: { version: 4, id: 'sample', isSeeded: false, createdAt: 0 },
    inheritedEventCount: 0,
    events: rows.map((e, seq) => ({ ...e, seq, time: seq })),
  }
  function outcome(run) {
    try {
      run(artifact, known)
      return null
    } catch (err) {
      assert.equal(err.constructor.name, 'SessionFormatError')
      return err.message
    }
  }
  const truth = outcome(original)
  for (const run of validators.slice(1)) assert.equal(outcome(run), truth)
  if (expected === true) assert.equal(truth, null)
  if (expected instanceof RegExp) assert.match(truth, expected)
  counts[truth === null ? 'accepted' : 'rejected']++
}

const examples = [
  [[], true],
  [[one], true],
  [[one, first], true],
  [[one, schedule(2), start(2), first], true],
  [[one, schedule(2), first, first], /repeats/],
  [[one, schedule(2), first, start(1, 'id', { step: 2 })], /coordinates/],
  [[first], /no prior/],
  [[one, start(0)], /no prior/],
  [[one, start(Number.MAX_SAFE_INTEGER)], /no prior/],
  [[one, start(2)], /no prior/],
  [[one, schedule(3, 'changed')], /skips/],
  [[one, schedule(2, 'changed')], /keep one/],
  [[one, schedule(1, 'id', { policyKey: 'other' })], /keep one/],
  [[one, schedule(1, 'other', { policyKey: 'other' }), schedule(2), start(1, 'other'), first], true],
  [[one, ...begin(1, 'p2').slice(2), schedule(1, 'b', { provider: 'p2' }), first], true],
  [[one, ...end(1), ...begin(2), schedule(1, 'b', { turn: 2 }), first], true],
  [[one, ...end(1), ...begin(2), schedule(1, 'id', { turn: 2 })], /keep one/],
  [[one, ...end(1), ...begin(2), start(1, 'id', { turn: 2 })], /coordinates/],
  [[one, row('step/end', { turn: 1, step: 1 }), schedule(2), first], true],
  [[schedule(1, '__proto__'), start(1, '__proto__')], true],
  [[schedule(1, 'a\n,"\u0000🌊'), start(1, 'a\n,"\u0000🌊')], true],
]
for (const [rows, expected] of examples) check([...begin(), ...rows], expected)
for (const retry of [-1, -0, 0.5, null, '', '1', 2 ** 53]) check([...begin(), one, start(retry)], /retry/)
const alphabet = [one, first, schedule(2), start(2), schedule(1, 'q', { policyKey: 'q' }), start(1, 'q')]
function enumerate(prefix, depth) {
  check([...begin(), ...prefix])
  if (depth > 0) for (const row of alphabet) enumerate([...prefix, row], depth - 1)
}
enumerate([], 4)
const stress = []
for (let turn = 1; turn <= 20; turn++) {
  stress.push(...begin(turn))
  for (let n = 1; n <= 500; n++) stress.push(schedule(n, String(turn), { turn }))
  for (let n = 500; n >= 1; n--) stress.push(start(n, String(turn), { turn }))
  stress.push(...end(turn))
}
check(stress, true)
check([...stress, start(1, '1')], /repeats/)
console.log(JSON.stringify({ validators: validators.length, ...counts }))
