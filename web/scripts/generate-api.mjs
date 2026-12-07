import { execFileSync } from 'node:child_process'
import { readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import openapiTS, { astToString } from 'openapi-typescript'

const exporter = fileURLToPath(new URL('../../scripts/export_openapi.py', import.meta.url))
const output = new URL('../src/api/generated.ts', import.meta.url)
const schema = execFileSync('python', ['-X', 'utf8', exporter], { encoding: 'utf8' })
const ast = await openapiTS(schema, { alphabetize: true, defaultNonNullable: false })
const generated = '// Generated from OpenAPI. Run pnpm gen:api to update.\n\n' + astToString(ast)

if (process.argv.includes('--check')) {
  if (readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== generated) {
    console.error('OpenAPI types changed. Run pnpm gen:api and review src/api/generated.ts.')
    process.exitCode = 1
  }
} else {
  writeFileSync(output, generated)
}
