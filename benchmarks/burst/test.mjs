import assert from 'node:assert/strict'
import { constants, zstdCompress, zstdCompressSync, zstdDecompressSync } from 'node:zlib'
import { promisify } from 'node:util'
import { setImmediate as immediate } from 'node:timers/promises'
import { encoder } from './encoder.mjs'

const asyncCompress = promisify(zstdCompress)
const samples = [
  '', Buffer.alloc(8192, 65), '汉'.repeat(2730) + 'ok', '🙌'.repeat(2048),
  '汉'.repeat(2731), '🙌'.repeat(2049), Buffer.alloc(8193), Buffer.alloc(1024 * 1024, 255),
]
for (const policy of ['A', 'S', 'G']) {
  let calls = ''
  const wrap = (code, fn) => (input, options) => {
    calls += code
    assert.equal(options.params[constants.ZSTD_c_checksumFlag], 1)
    return fn(input, options)
  }
  const run = encoder(policy, wrap('S', zstdCompressSync), wrap('A', asyncCompress))
  function verify(frame, input) {
    assert(frame[4] & 4, 'missing checksum flag')
    assert(zstdDecompressSync(frame).equals(Buffer.from(input)))
  }
  for (const input of samples) {
    await immediate()
    calls = ''
    verify(await run(input), input)
    assert.equal(calls, policy === 'A' || Buffer.byteLength(input) > 8192 ? 'A' : 'S')
  }
  for (const n of [1, 32, 1]) {
    await immediate()
    calls = ''
    const inputs = Array.from({ length: n }, (_, i) => Buffer.alloc(8192, i))
    const frames = await Promise.all(inputs.map(run))
    assert.equal(calls, policy === 'G' ? 'S' + 'A'.repeat(n - 1) : policy.repeat(n))
    frames.forEach((frame, i) => verify(frame, inputs[i]))
  }
  if (policy === 'G') {
    await immediate()
    calls = ''
    const large = run(samples[4])
    verify(await run('first'), 'first')
    verify(await run('second'), 'second')
    assert.equal(calls, 'ASA', 'large inputs do not spend allowance, microtasks cannot reset it')
    verify(await large, samples[4])
    let attempts = 0
    const broken = encoder('G', () => { attempts++; throw Error('sync failure') })
    await assert.rejects(broken('x'), /sync failure/)
    verify(await broken('y'), 'y')
    await immediate()
    await assert.rejects(broken('z'), /sync failure/)
    assert.equal(attempts, 2)
  }
}
console.log('A S G verified for routing, checksums, bytes, bursts, reset and rejected calls')
