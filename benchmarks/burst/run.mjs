// Independent codec diagnostic. One child at a time, no SDK or session files.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { appendFileSync, writeFileSync } from 'node:fs'
import { setImmediate as immediate } from 'node:timers/promises'
import { zstdDecompressSync } from 'node:zlib'
import { encoder } from './encoder.mjs'

const orders = ['ASG', 'SGA', 'GAS', 'GSA', 'SAG', 'AGS']
const [action, policy, width] = process.argv.slice(2)
const sorted = values => [...values].sort((x, y) => x - y)
const stats = values => {
  const xs = sorted(values)
  return { median: xs[20], p95: xs[38] }
}

async function measure(n) {
  assert([1, 32].includes(n))
  assert.equal(process.env.UV_THREADPOOL_SIZE, '4')
  const run = encoder(policy)
  const payloads = Array.from({ length: n }, (_, i) => {
    const prefix = ('{"id":' + i + ',"body":"').padEnd(8189, 'the quick brown fox jumps over the lazy dog. ')
    const bytes = Buffer.from(prefix + '"}\n')
    assert.equal(bytes.length, 8192)
    return bytes
  })
  const wall = [], lag = []
  let decoded = 0
  for (let round = -5; round < 41; round++) {
    await immediate()
    const start = performance.now()
    const probe = immediate().then(() => performance.now() - start)
    const frames = await Promise.all(payloads.map(b => run(b)))
    const elapsed = performance.now() - start
    const delay = await probe
    for (const [i, frame] of frames.entries()) {
      assert(frame[4] & 4, 'missing checksum flag')
      assert(zstdDecompressSync(frame).equals(payloads[i]), 'decoded bytes differ')
      decoded++
    }
    if (round >= 0) {
      wall.push(elapsed)
      lag.push(delay)
    }
  }
  return { wall, lag, decoded, wallMs: stats(wall), lagMs: stats(lag) }
}

function collect(file) {
  const meta = { schema: 'dsh-burst-v1', node: process.version, platform: process.platform,
    arch: process.arch, pool: 4, bytes: 8192, warmup: 5, measured: 41, timeoutMs: 60000 }
  writeFileSync(file, JSON.stringify(meta) + '\n', { flag: 'wx' })
  let complete = 0
  for (const [index, order] of orders.entries()) {
    for (const n of index % 2 ? [32, 1] : [1, 32]) {
      for (const arm of order) {
        const child = spawnSync(process.execPath, [import.meta.filename, '--child', arm, String(n)], {
          encoding: 'utf8', timeout: meta.timeoutMs, windowsHide: true,
          env: { ...process.env, UV_THREADPOOL_SIZE: String(meta.pool) },
        })
        const row = { block: index + 1, n, arm, exit: child.status }
        if (child.error) row.failure = child.error.code === 'ETIMEDOUT' ? 'timeout' : 'spawn'
        else if (child.status !== 0) row.failure = child.signal ? 'signal' : 'nonzero'
        else {
          try {
            const result = JSON.parse(child.stdout)
            assert(result.decoded === 46 * n && result.wall.length === 41 && result.lag.length === 41)
            row.result = result
            complete++
          } catch {
            row.failure = 'output'
          }
        }
        appendFileSync(file, JSON.stringify(row) + '\n')
        if (row.failure) console.error(row.block, n, arm, row.failure, child.stderr || '')
      }
    }
  }
  console.log(complete + '/36 children complete')
  if (complete !== 36) process.exitCode = 1
}

assert.equal(process.version, 'v24.22.3')
assert.equal(process.arch, 'x64')
assert(['win32', 'linux'].includes(process.platform))
if (action === '--child') console.log(JSON.stringify(await measure(Number(width))))
else {
  assert(action && !policy, 'node run.mjs <fresh-output.jsonl>')
  collect(action)
}
