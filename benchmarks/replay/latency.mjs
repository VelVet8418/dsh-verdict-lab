/** A queueing diagnostic for the encoder alone. No sessions, agents or disk latency. */
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { writeFileSync } from 'node:fs'
import { promisify } from 'node:util'
import { constants, zstdCompress, zstdDecompressSync } from 'node:zlib'
import { setImmediate as immediate } from 'node:timers/promises'
import { compressZstdFrame } from '../frames/codec.mts'

const [action, variant, count] = process.argv.slice(2)
const median = xs => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)]
const p95 = xs => [...xs].sort((a, b) => a - b)[Math.ceil(0.95 * xs.length) - 1]
const options = { params: { [constants.ZSTD_c_checksumFlag]: 1 } }
const asyncCompress = promisify(zstdCompress)
async function original(input) {
  return asyncCompress(input, options)
}

async function measure(n) {
  assert([1, 32].includes(n) && ['before', 'after'].includes(variant))
  const run = variant === 'before' ? original : compressZstdFrame
  const data = Array.from({ length: n }, (_, i) => {
    const text = ('{"id":' + i + ',"body":"').padEnd(8189, 'the quick brown fox jumps over the lazy dog. ')
    const bytes = Buffer.from(text + '"}\n')
    assert.equal(bytes.length, 8192)
    return bytes
  })
  const wall = [], immediateLag = []
  for (let round = -5; round < 41; round++) {
    await immediate()
    const start = performance.now()
    const observed = immediate().then(() => performance.now() - start)
    const output = await Promise.all(data.map(b => run(b)))
    const elapsed = performance.now() - start
    const lag = await observed
    for (const [i, frame] of output.entries()) assert(zstdDecompressSync(frame).equals(data[i]))
    if (round >= 0) {
      wall.push(elapsed)
      immediateLag.push(lag)
    }
  }
  return { variant, count: n, rounds: wall.length, wall, immediateLag, medianWall: median(wall),
    medianLag: median(immediateLag), p95Lag: p95(immediateLag) }
}

if (action === '--child') {
  console.log(JSON.stringify(await measure(Number(count))))
} else {
  assert(action && !variant, 'node latency.mjs <output-file.json>')
  const rows = []
  for (let pair = 1; pair <= 6; pair++) {
    for (const n of pair % 2 ? [1, 32] : [32, 1]) {
      for (const side of pair % 2 ? ['before', 'after'] : ['after', 'before']) {
        const p = spawnSync(process.execPath, [import.meta.filename, '--child', side, String(n)], {
          stdio: ['ignore', 'pipe', 'pipe'], encoding: 'utf8', timeout: 30_000,
          env: { ...process.env, UV_THREADPOOL_SIZE: '4' }, windowsHide: true,
        })
        assert.equal(p.status, 0, p.stderr)
        rows.push({ pair, ...JSON.parse(p.stdout) })
      }
    }
  }
  writeFileSync(action, JSON.stringify({ node: process.version, platform: process.platform, rows }) + '\n', { flag: 'wx' })
  console.log('Completed', rows.length, 'independent processes')
}
