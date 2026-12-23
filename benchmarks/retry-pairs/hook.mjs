// Identical preload for both sides. Verify that the measured worker used its assigned source.
import { strict as assert } from 'node:assert'
import { createHash } from 'node:crypto'
import { readFileSync, realpathSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { pathToFileURL } from 'node:url'

const sha = data => createHash('sha256').update(data).digest('hex')
const target = realpathSync(process.env.PAIR_ENTRY)
const url = pathToFileURL(target).href
const original = readFileSync(target)
const candidate = readFileSync(new URL('./candidate.js', import.meta.url))
assert.equal(sha(original), '9e643199d522a4fb729fe512fe60216c49cc9066ac7829590ddf27d2264e4817')
assert.equal(sha(candidate), '650b0bad1b60b881d4bbf24a2f230603a2ec4880ae70233af143f8a7be67b7f1')
assert.ok(['A', 'B'].includes(process.env.PAIR_SIDE))
const source = process.env.PAIR_SIDE === 'A' ? original : candidate
let hits = 0
registerHooks({
  load(specifier, context, next) {
    if (specifier !== url) return next(specifier, context)
    hits++
    return { format: 'module', source, shortCircuit: true }
  },
})
globalThis.pairReceipt = records => {
  assert.equal(hits, 1)
  assert.equal(records.length, 30123)
  return { hits, entrySha256: sha(source), recordsSha256: sha(JSON.stringify(records)) }
}
