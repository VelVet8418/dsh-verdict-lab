// Check the changed TypeScript file against the installed runtime declarations.
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { resolve, join } from 'node:path'
import { spawnSync } from 'node:child_process'
import { applyPatch } from './register.mjs'

const modules = resolve(process.env.DSH_RETRY_MODULES)
const root = resolve(process.env.DSH_RETRY_SOURCE)
const tsc = process.argv[2] || join(root, 'node_modules/typescript/bin/tsc')
const file = join(root, 'packages/session/session-format-v3-to-v4/src/relationships.ts')
const source = readFileSync(file, 'utf8').replaceAll('\r\n', '\n')
const dir = mkdtempSync(join(tmpdir(), 'dsh-retry-typecheck-'))
try {
  writeFileSync(join(dir, 'relationships.ts'), applyPatch(source, 'index.patch'))
  const config = {
    compilerOptions: {
      target: 'ES2023', module: 'ESNext', moduleResolution: 'Bundler',
      strict: true, noUncheckedIndexedAccess: true, exactOptionalPropertyTypes: true,
      noPropertyAccessFromIndexSignature: true, noEmit: true,
      types: ['node'], typeRoots: [join(modules, '@types')],
      paths: {
        '@deepseek-ai/dsh-session-format': [join(modules, '@deepseek-ai/dsh-session-format/lib/types/index.d.ts')],
      },
    },
    files: ['relationships.ts'],
  }
  const project = join(dir, 'tsconfig.json')
  writeFileSync(project, JSON.stringify(config))
  const result = spawnSync(process.execPath, [tsc, '-p', project], { stdio: 'inherit' })
  if (result.error) throw result.error
  process.exitCode = result.status ?? 1
} finally {
  rmSync(dir, { recursive: true, force: true })
}
