import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempDisposableSync, readFileSync, writeFileSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { mock } from 'node:test'
import { pathToFileURL } from 'node:url'
import { isDeepStrictEqual } from 'node:util'

const [, , checkout, phase] = process.argv
assert(checkout && ['before', 'after'].includes(phase), 'node run.mjs <DSH checkout> before|after')
const repoRoot = resolve(checkout)
const commit = '9e7a0955611d0ce6ad198b8b750cbb90ee1d120b'
const git = (cwd, ...args) => execFileSync('git', ['-c', 'core.autocrlf=false', ...args], {
  cwd, encoding: 'utf8', env: { ...process.env, GIT_CEILING_DIRECTORIES: dirname(cwd) },
})
assert.equal(git(repoRoot, 'rev-parse', 'HEAD').trim(), commit)
const source = file => git(repoRoot, 'show', commit + ':' + file)
const url = (root, file) => pathToFileURL(join(root, file)).href
const guide = 'docs/user/develop/basic/publish'
const cli = 'apps/cli/src/args.ts'
const ui = 'packages/client/ui-settings-account'
const balance = ui + '/src/client/formatBalance.ts'
const { translationPairPaths, computeTranslationPairingRecord, renderTranslationPairingRecord } =
  await import(url(repoRoot, 'scripts/translation-pairing-record.ts'))
const { parseTranslationPairingManifest, translationPairSourcePredicate } =
  await import(url(repoRoot, 'scripts/translation-pairing.ts'))
const manifest = parseTranslationPairingManifest(source('scripts/translation-pairing.manifest.json'))
const paths = translationPairPaths(guide + '.md')
const version = JSON.parse(source('package.json')).version
const temp = mkdtempDisposableSync(join(tmpdir(), 'dsh-check-'))
const read = file => readFileSync(join(temp.path, file), 'utf8')

try {
  for (const file of [cli, balance, ...Object.values(paths)]) {
    const target = join(temp.path, file)
    mkdirSync(dirname(target), { recursive: true })
    writeFileSync(target, source(file))
  }
  writeFileSync(join(temp.path, 'package.json'), '{"type":"module"}')
  if (phase === 'after') {
    const patches = ['publish.patch', 'balance.patch'].map(file => join(import.meta.dirname, file))
    git(temp.path, 'apply', '--check', '--whitespace=error-all', ...patches)
    git(temp.path, 'apply', '--whitespace=error-all', ...patches)
  }

  // Resolve only the two bare dependency imports as if the copies were in the workspace.
  const originals = new Map([cli, balance].map(file => [url(temp.path, file), url(repoRoot, file)]))
  const hook = registerHooks({
    resolve(id, context, next) {
      const parentURL = originals.get(context.parentURL)
      return parentURL ? next(id, { ...context, parentURL }) : next(id, context)
    },
  })
  const { parseDshArgs } = await import(url(temp.path, cli))
  const { formatBalance } = await import(url(temp.path, balance))
  hook.deregister()

  const en = read(paths.source)
  const zh = read(paths.zh)
  const record = computeTranslationPairingRecord(paths, en, zh, {
    repoRoot, isTranslationPairSource: translationPairSourcePredicate(manifest),
  })
  assert.equal(read(paths.meta), renderTranslationPairingRecord(paths, record))
  console.log(phase, version, process.version, 'ICU', process.versions.icu, 'pair record OK')

  const parse = command => parseDshArgs(command.split(' ').slice(1), version)
  const missing = { mode: 'exit', exitCode: 1 }
  console.log('Negative control (expect one missing-profile diagnostic)')
  assert.deepEqual(parse('dsh plugin add your-package --profile demo'), missing)
  let commandErrors = 0
  for (const [lang, doc] of [['en', en], ['zh', zh]]) {
    const lines = doc.split('\n')
    const pkg = JSON.parse(lines.slice(35, 43).join('\n'))
    const tgz = './' + pkg.name + '-' + pkg.version + '.tgz'
    for (const [i, target] of ['your-package', tgz].entries()) {
      const command = lines[184 + i].match(/`(dsh plugin [^`]+)`/)[1]
      const result = parse(command)
      const expected = { mode: 'plugin', profile: 'demo', args: ['add', target] }
      console.log(lang, command, '=>', JSON.stringify(result))
      if (phase === 'before') assert.deepEqual(result, missing)
      if (!isDeepStrictEqual(result, expected)) commandErrors++
      if (i === 1 && !command.endsWith(' ' + tgz)) console.log(lang, 'expected file', tgz)
    }
  }

  let displayErrors = 0
  const spec = source(ui + '/tests/formatBalance.client.spec.ts')
  const cases = [...spec.matchAll(/\['([^']+)', '([^']+)'\]/g)].map(([, input, output]) => [input, '¥', output])
  assert.equal(cases.length, 12)
  cases.push(['999.999', '$', '$999.99'], ['-999.994', '$', '-$999.99'],
    ['-999.995', '$', '-$1,000.00'], ['1e3', '¥', '¥1,000.00'], ['12345.678', '$', '$12,345.67'])
  const locales = ['en-US', 'zh-CN', 'de-DE', 'pt-BR', 'fr-FR', 'es-ES']
  for (const locale of locales) {
    assert.equal(new Intl.NumberFormat(locale).resolvedOptions().locale, locale)
    // Only supply an omitted default locale. Keep explicit locales and native ICU formatting.
    for (const type of [Number, BigInt]) {
      const original = type.prototype.toLocaleString
      mock.method(type.prototype, 'toLocaleString', function (locales = locale, options) {
        return original.call(this, locales, options)
      })
    }
    try {
      for (const [input, symbol, expected] of cases) {
        const actual = formatBalance(input, symbol)
        if (actual === expected) continue
        console.log(locale, input, actual, 'expected', expected)
        displayErrors++
      }
    } finally {
      mock.restoreAll()
    }
  }
  console.log('mismatches:', commandErrors + '/4 commands,', displayErrors + '/' + cases.length * locales.length, 'balances')
  process.exitCode = commandErrors + displayErrors === 0 ? 0 : 1
} finally {
  temp.remove()
}
