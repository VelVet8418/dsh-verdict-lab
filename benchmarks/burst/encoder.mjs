import { constants, zstdCompress, zstdCompressSync } from 'node:zlib'
import { promisify } from 'node:util'

const compress = promisify(zstdCompress)
const options = { params: { [constants.ZSTD_c_checksumFlag]: 1 } }
const small = input => input.length <= 8192 && Buffer.byteLength(input) <= 8192

// Instantiate once per child. Share one allowance across all simultaneous callers.
export function encoder(policy, sync = zstdCompressSync, asyncCompress = compress) {
  if (policy === 'A') return async input => asyncCompress(input, options)
  if (policy === 'S') return async input =>
    small(input) ? sync(input, options) : asyncCompress(input, options)
  if (policy !== 'G') throw new RangeError('unknown policy')
  let busy = false
  function reset() { busy = false }
  return async input => {
    if (!busy && small(input)) {
      busy = true
      setImmediate(reset).unref()
      return sync(input, options)
    }
    return asyncCompress(input, options)
  }
}
