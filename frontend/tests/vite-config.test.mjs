import assert from 'node:assert/strict'
import fs from 'node:fs'

const source = fs.readFileSync(new URL('../vite.config.ts', import.meta.url), 'utf8')

assert.match(source, /process\.env\.VITE_BACKEND_PROXY_TARGET/)
console.log('vite proxy config contract passed')
