// The synthetic CLI loads a pinned local copy in memory. Installed files stay untouched.
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { createHash } from 'node:crypto'

const read = file => readFileSync(file, 'utf8')
const hash = code => createHash('sha256').update(code).digest('hex')
function pinned(file, sha) {
  const code = read(file)
  assert.equal(hash(code), sha, 'unexpected npm bytes in ' + file)
  return code
}
function once(code, find, replacement) {
  assert.equal(code.split(find).length, 2, 'unexpected marker ' + find)
  return code.replace(find, () => replacement)
}
function resolver(name) {
  const code = read(join(import.meta.dirname, '../resolver', name + '-count.mjs'))
  return code.slice(code.indexOf('function prefixes('), code.indexOf('\nexport { compileResolution }'))
}
function speedup(code) {
  code = once(code, 'zstdCompress, zstdDecompress,', 'zstdCompress, zstdCompressSync, zstdDecompress,')
  code = once(code, 'const ZSTD_MAGIC = 4247762216;', 'const SYNC_FRAME_MAX_BYTES = 8192;\nconst ZSTD_MAGIC = 4247762216;')
  const old = 'return zstdCompressAsync(input, CHECKSUM_OPTIONS);'
  return once(code, old, 'if (input.length <= SYNC_FRAME_MAX_BYTES && Buffer.byteLength(input) <= SYNC_FRAME_MAX_BYTES) return zstdCompressSync(input, CHECKSUM_OPTIONS);\n\t' + old)
}
function instrument(code) {
  const marker = 'async appendLines(meta, events) {'
  const start = code.indexOf(marker)
  const end = code.indexOf('async rollbackAppend(', start)
  assert(start > 0 && end > start)
  let part = code.slice(start, end)
  part = once(part, marker, marker + '\nconst row=[events.length,events.at(-1).type,performance.now()]; labRows.push(row);')
  for (const anchor of ['const content = await this.encodeEventBatch(events);', 'const handle = await open(path, "a");',
    'const { size: before } = await handle.stat();', 'await handle.writeFile(content);', 'await handle.sync();', 'await handle.close();']) {
    part = once(part, anchor, anchor + 'row.push(performance.now());')
  }
  const prefix = [
    'import { writeFileSync as saveLab } from "node:fs";',
    'const labRows=[]; const labSizes=[];',
    'process.once("exit",()=>saveLab(join(process.env.DSH_HOME,"frames.json"),JSON.stringify({rows:labRows,sizes:labSizes})));',
    '',
  ].join('\n')
  const entry = 'async function compressZstdFrame(input) {'
  return prefix + once(code.slice(0, start) + part + code.slice(end), entry, entry + ' labSizes.push(Buffer.byteLength(input));')
}

export function setup(dir, runtime, sdk, variant, trace) {
  const dest = join(dir, 'cli/lib')
  const cli = join(runtime, '@deepseek-ai/dsh')
  const base = join(runtime, '@deepseek-ai/dsh-app-boot/lib/index.js')
  const file = join(runtime, '@deepseek-ai/dsh-session-persistence-jsonl/lib/index.js')
  const pins = {
    'package.json': 'ba5e70851398da971e5ab454c2d104abaa487890cee60af0ea29ff7e295c9181',
    'lib/bin.js': 'd35e3bd512c438ff509e4b0d0a39fc63d07076d340ea9d6a2a848c3a7c7e74ce',
    'lib/bin-W6I3O0EG.js': '2bd4d727edb90f1cd333a524685292ef1c7a874986bbd0543deb984e3d0d7002',
    'lib/profile-boot.js': 'efa76c2a5a607adf80264a627fce1c2778569420c4035dd1a8d7ee27712f30fb',
    'lib/profile-boot-CNviJeja.js': '7c882bae3a49075290d18406abaad00e1a4ac8c4225c610db4028d51aada4a81',
  }
  mkdirSync(dest, { recursive: true })
  mkdirSync(join(dir, 'sdk'))
  writeFileSync(join(dir, 'package.json'), '{"type":"module","private":true}\n')
  writeFileSync(join(dir, 'sdk/index.js'), pinned(join(sdk, 'lib/index.js'), 'bcd985e7bdf8d60b822f076551cbfcce3317e318c6f0b30e2030c4543de7cdef'))
  for (const [name, sha] of Object.entries(pins)) {
    let code = pinned(join(cli, name), sha)
    if (name === 'lib/bin.js') code += "\nimport './observe.mjs'\n"
    if (name.startsWith('lib/profile-boot-')) {
      code = once(code, 'const INSTALL_ANCHOR = fileURLToPath(new URL("../package.json", import.meta.url));',
        'const INSTALL_ANCHOR = ' + JSON.stringify(join(cli, 'package.json')) + ';')
    }
    writeFileSync(join(dir, 'cli', name), code)
  }
  const installed = pinned(base, '97f6fdd5beb6eaa9765ed113c090ce3385f23e0891748ea167237cd9799efbfe')
  const boot = once(installed, resolver('published'), resolver('candidate'))
  assert.equal(hash(boot), 'c8a0d24301b1419137d81fe60677355f2b6476d4feed2fc591f171c6712a8283')
  const log = pinned(file, '062bedf05da1c2963f1549e2dcdff875cee774e92aeef1493078df1309a3ff05')
  const storage = variant === 'after' ? speedup(log) : log
  const served = trace ? instrument(storage) : storage
  writeFileSync(join(dest, 'resolver.js'), boot)
  writeFileSync(join(dest, 'log.js'), served)
  const entries = [[pathToFileURL(base).href, 'resolver.js'], [pathToFileURL(file).href, 'log.js']]
  writeFileSync(join(dest, 'observe.mjs'), [
    'import { registerHooks } from "node:module"',
    'import { readFileSync, writeFileSync } from "node:fs"',
    'import { join } from "node:path"',
    'const sources = new Map(' + JSON.stringify(entries) + ')',
    'const used = new Set()',
    'registerHooks({load(url,ctx,next){',
    '  const file=sources.get(url)',
    '  if (!file) return next(url,ctx)',
    '  used.add(file)',
    '  return {format:"module",source:readFileSync(new URL(file, import.meta.url),"utf8"),shortCircuit:true}',
    '}})',
    'process.once("exit",()=>writeFileSync(join(process.env.DSH_HOME,"used.json"),JSON.stringify([...used].sort())))',
    '',
  ].join('\n'))
  return { resolver: hash(boot), storage: hash(storage), loaded: hash(served) }
}
