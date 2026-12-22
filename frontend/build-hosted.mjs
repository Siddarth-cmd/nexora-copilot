import { build } from 'vite'
import { writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'

const allowed = ['VITE_API_BASE_URL', 'VITE_SUPABASE_URL', 'VITE_SUPABASE_PUBLISHABLE_KEY']
const { VITE_API_BASE_URL: api, VITE_SUPABASE_URL: auth, VITE_SUPABASE_PUBLISHABLE_KEY: key } = process.env
if (Object.keys(process.env).some(k => /^VITE_/i.test(k) && !allowed.includes(k)) ||
    !/^https:\/\/[a-z0-9-]+\.onrender\.com$/.test(api ?? '') ||
    !/^https:\/\/[a-z0-9]+\.supabase\.co$/.test(auth ?? '') ||
    !/^sb_publishable_[A-Za-z0-9_-]+$/.test(key ?? '') || key === 'sb_publishable_local_only') {
  throw Error('Expected only the hosted Render origin, Supabase project origin and publishable key')
}

// Never load local .env files or replace the native dist directory.
const outDir = resolve('dist-hosted')
await build({ envDir: false, build: { outDir } })
await writeFile(resolve(outDir, '_headers'), `/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: no-referrer
  X-Robots-Tag: noindex
  Content-Security-Policy: default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; frame-src 'self' blob:; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; connect-src 'self' ${api} ${auth}; worker-src 'self' blob:
`)
