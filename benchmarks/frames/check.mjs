/** Offline Node 24 frame checks. No DSH installation, filesystem writes or model. */
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { promisify } from 'node:util'
import { constants, zstdCompress, zstdCompressSync, zstdDecompressSync } from 'node:zlib'

const pins = {
  'codec.mts': '226b0fef58d9f526d4f4fdd11c28b46ae0a79ea1ac1ad03ff043bb93b66f1e3e',
  'small-frame.patch': '2e8ae4cb9de55dd480c5eae558312bf8bb62da2258e06eacdd6062e7309c80a8',
  'small-frame-test.patch': '163e9e962c9303b11b47f9ad94bc3f77878323adc2a247373d2a7db4beb2c5ad',
}
for (const [file, expected] of Object.entries(pins)) {
  const text = readFileSync(new URL(file, import.meta.url), 'utf8').replaceAll('\r\n', '\n')
  assert.equal(createHash('sha256').update(text).digest('hex'), expected, file)
}
const {
  compressZstdFrame, decompressZstdFrame, decompressZstdPrefix, scanZstdFrames,
} = await import('./codec.mts')

const options = { params: { [constants.ZSTD_c_checksumFlag]: 1 } }
const asyncCompress = promisify(zstdCompress)
const cases = [
  '', 'x', '旅途 🧭\n', 'x'.repeat(8191), 'x'.repeat(8192), 'x'.repeat(8193),
  '汉'.repeat(2730) + 'ab', '汉'.repeat(2731), '🙂'.repeat(2048), '🙂'.repeat(2048) + 'x',
  Buffer.alloc(8191, 0xFF), Buffer.alloc(8192, 0xAC), Buffer.alloc(8193, 0xAB),
  Buffer.from([0, 1, 2, 0xFF, 0x80]), Buffer.alloc(1024 * 1024, 0x72),
]
let unequal = 0
let small = 0
const mixed = []
for (const input of cases) {
  const expected = typeof input === 'string' ? Buffer.from(input, 'utf8') : Buffer.from(input)
  const original = await asyncCompress(input, options)
  const candidate = await compressZstdFrame(input)
  if (expected.length <= 8192) small++
  if (!original.equals(candidate)) unequal++
  for (const encoded of [original, candidate]) {
    assert.equal(encoded.readUInt8(4) & 0x04, 0x04, 'checksum flag')
    assert.deepEqual(scanZstdFrames(encoded), { frames: [{ start: 0, end: encoded.length }] })
    assert.ok((await decompressZstdFrame(encoded)).equals(expected))
    assert.ok(zstdDecompressSync(encoded).equals(expected))
    const damaged = Buffer.from(encoded)
    damaged[damaged.length - 1] ^= 1
    assert.deepEqual(scanZstdFrames(damaged), scanZstdFrames(encoded), 'checksum damage retains frame boundaries')
    await assert.rejects(decompressZstdFrame(damaged), /checksum/i)
    mixed.push({ encoded, expected })
  }
  // Compare against this runtime's selected encoder. Vitest independently checks call counts.
  const selected = expected.length <= 8192 ? zstdCompressSync(input, options) : original
  assert.ok(candidate.equals(selected))
}

const bytes = Buffer.concat(mixed.map(entry => entry.encoded))
const { frames, tornStart } = scanZstdFrames(bytes)
assert.equal(tornStart, undefined)
assert.equal(frames.length, mixed.length)
for (const [i, { start, end }] of frames.entries()) {
  assert.equal(start, i === 0 ? 0 : frames[i - 1].end)
  const decoded = await decompressZstdFrame(bytes.subarray(start, end))
  assert.ok(decoded.equals(mixed[i].expected), 'ordered mixed-frame decode')
}
assert.equal(frames.at(-1).end, bytes.length)

const record = '{"line":"可恢复 🧭"}' + '\n'
const payload = record + '{"line":"pending'
const tail = await compressZstdFrame(payload)
for (const cut of [1, 3, tail.length - 1]) {
  const truncated = Buffer.concat([bytes, tail.subarray(0, cut)])
  assert.deepEqual(scanZstdFrames(truncated), { frames, tornStart: bytes.length })
}
const incomplete = tail.subarray(0, -1)
await assert.rejects(decompressZstdFrame(incomplete))
const recovered = await decompressZstdPrefix(incomplete)
assert.equal(recovered.toString('utf8'), payload)
assert.equal(recovered.subarray(0, recovered.lastIndexOf(0x0A) + 1).toString('utf8'), record)
const badHeader = Buffer.from(tail)
badHeader[0] ^= 1
assert.throws(() => scanZstdFrames(Buffer.concat([bytes, badHeader])), /invalid frame magic/)
console.log(JSON.stringify({
  node: process.version, inputs: cases.length, atMost8192Bytes: small, differentEncodings: unequal,
  orderedFrames: frames.length, rejectedChecksums: mixed.length, detectedTornCuts: 3,
  completeLinesInRecoveredPrefix: 1, rejectedInvalidMagic: true,
}))
