// Patch just the resolved rc.4 ESM entry in memory. Fail closed on any version drift.
import { createHash } from 'node:crypto'
import { readFileSync, realpathSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import assert from 'node:assert/strict'

const root = process.env.DSH_RETRY_MODULES
if (!root) throw new Error('Set DSH_RETRY_MODULES to the absolute runtime/node_modules path')
const path = realpathSync(resolve(root, '@deepseek-ai/dsh-session-format-v3-to-v4/lib/index.js'))
export const entry = pathToFileURL(path).href
const sha = source => createHash('sha256').update(source).digest('hex')
const original = readFileSync(path, 'utf8').replaceAll('\r\n', '\n')
assert.equal(sha(original), '9e643199d522a4fb729fe512fe60216c49cc9066ac7829590ddf27d2264e4817')

export function applyPatch(text, filename) {
  const patch = readFileSync(new URL(filename, import.meta.url), 'utf8').replaceAll('\r\n', '\n')
  const lines = text.split('\n')
  const output = []
  let pos = 0
  for (const hunk of patch.split('\n@@ -').slice(1)) {
    const [head, ...body] = hunk.split('\n')
    const start = Number.parseInt(head, 10) - 1
    assert.ok(start >= pos && start < lines.length)
    output.push(...lines.slice(pos, start))
    pos = start
    for (const row of body) {
      if (!row) continue
      assert.ok(' +-'.includes(row[0]))
      if (row[0] !== '+') assert.equal(lines[pos++], row.slice(1))
      if (row[0] !== '-') output.push(row.slice(1))
    }
  }
  return output.concat(lines.slice(pos)).join('\n')
}
const source = applyPatch(original, 'runtime.patch')
assert.equal(sha(source), '650b0bad1b60b881d4bbf24a2f230603a2ec4880ae70233af143f8a7be67b7f1')
export let hits = 0
registerHooks({
  load(url, context, next) {
    if (url !== entry) return next(url, context)
    hits++
    return { format: 'module', source, shortCircuit: true }
  },
})
