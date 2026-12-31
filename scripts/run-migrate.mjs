// ═══════════════════════════════════════════════════════════════
// BANDHAN — Self-healing migration runner for the build pipeline.
//
// 1. No PostgreSQL DATABASE_URL (local compile build)  → skip.
// 2. DB host unreachable from this environment         → skip.
// 3. `prisma migrate deploy` normally.
// 4. If deploy fails (classic P3005: schema exists but no
//    migration history, e.g. DB was created via `db push`):
//      a. Apply the additive migration DDL directly via
//         `prisma db execute` (every statement is IF NOT EXISTS —
//         idempotent, additive-only, zero data loss).
//      b. Baseline history: `prisma migrate resolve --applied`.
//      c. Re-run `prisma migrate deploy` to confirm clean state.
//
// All migrations in this project are ADDITIVE-ONLY
// (CREATE TABLE / ADD COLUMN / CREATE INDEX IF NOT EXISTS).
// ═══════════════════════════════════════════════════════════════
import net from 'node:net'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'

const SCHEMA = 'prisma/schema.prisma'

function parseHostPort(url) {
  try {
    const u = new URL(url)
    return { host: u.hostname, port: Number(u.port) || (u.protocol === 'postgresql:' ? 5432 : 0) }
  } catch {
    return null
  }
}

function canConnect(host, port, timeoutMs = 4000) {
  return new Promise((resolve) => {
    const socket = net.createConnection({ host, port })
    const done = (ok) => { socket.destroy(); resolve(ok) }
    socket.setTimeout(timeoutMs)
    socket.once('connect', () => done(true))
    socket.once('timeout', () => done(false))
    socket.once('error', () => done(false))
  })
}

function run(cmd, args) {
  const r = spawnSync(cmd, args, { stdio: 'inherit' })
  return r.status ?? 1
}

function listMigrations() {
  const dir = 'prisma/migrations'
  if (!fs.existsSync(dir)) return []
  return fs.readdirSync(dir)
    .filter((d) => {
      const p = path.join(dir, d)
      return fs.statSync(p).isDirectory() && fs.existsSync(path.join(p, 'migration.sql'))
    })
    .sort()
}

const RLS_FILE = path.join('scripts', 'rls-policies.sql')

/** Apply idempotent RLS policies (defense-in-depth, app runs as table owner → unaffected). */
function applyRls() {
  if (!fs.existsSync(RLS_FILE)) {
    console.warn('[RLS] scripts/rls-policies.sql not found — skipping (non-fatal).')
    return
  }
  console.log('[RLS] Applying idempotent RLS policies...')
  const r = run('npx', ['prisma', 'db', 'execute', '--schema', SCHEMA, '--file', RLS_FILE])
  if (r === 0) {
    console.log('[RLS] RLS policies applied/verified OK.')
  } else {
    // Fail-open: RLS is defense-in-depth; the app's Bearer-token API auth is
    // the primary layer. A transient DB hiccup must not block the deploy.
    console.warn('[RLS] WARN: RLS apply returned non-zero — deploy continues (fail-open by design).')
  }
}

const dbUrl = process.env.DATABASE_URL || ''
const isPostgres = dbUrl.startsWith('postgresql://') || dbUrl.startsWith('postgres://')
const parsed = parseHostPort(dbUrl)

if (!isPostgres || !parsed) {
  console.log('[MIGRATE] No PostgreSQL DATABASE_URL configured — skipping migration (local compile build).')
  process.exit(0)
}

const reachable = await canConnect(parsed.host, parsed.port)
if (!reachable) {
  console.log(`[MIGRATE] Database host ${parsed.host}:${parsed.port} unreachable from this environment — skipping migration.`)
  console.log('[MIGRATE] (In production the database is reachable and migrations run during deploy.)')
  process.exit(0)
}

console.log('[MIGRATE] Database reachable — running prisma migrate deploy...')
const firstRun = spawnSync('npx', ['prisma', 'migrate', 'deploy', '--schema', SCHEMA], { encoding: 'utf8' })
const firstOut = `${firstRun.stdout || ''}\n${firstRun.stderr || ''}`
if (firstOut.trim()) console.log(firstOut.trim().slice(-1500))
if (firstRun.status === 0) {
  console.log('[MIGRATE] migrate deploy OK.')
  applyRls()
  process.exit(0)
}

// ── Connectivity-class failures (paused project, tenant deregistered,
//    transient network) → fail-open, same philosophy as applyRls().
//    The schema is additive/idempotent and was applied on earlier deploys;
//    the next deploy against a live DB re-runs everything harmlessly. ──
const CONN_FAIL = /ENOTFOUND|tenant\/user|P1001|Can't reach database server|Connection refused|ECONNREFUSED|ETIMEDOUT|connection terminated|too many connections|Server has closed the connection|FATAL:.*(does not exist|not allowed|terminating)/i
if (CONN_FAIL.test(firstOut)) {
  console.warn('[MIGRATE] WARN: database paused/unreachable at session layer (pooler tenant missing or connection refused).')
  console.warn('[MIGRATE] Skipping migrations for this build (fail-open by design) — deploy continues.')
  console.warn('[MIGRATE] The next deploy with a live database will run migrations + RLS self-heal automatically.')
  process.exit(0)
}

// ── P3005 / no-migration-history self-healing ──────────────────
console.log('[MIGRATE] migrate deploy failed with a schema/history error (expected P3005 if DB predates migration history).')
console.log('[MIGRATE] Self-healing: applying additive DDL directly, then baselining history.')

const migrations = listMigrations()
if (migrations.length === 0) {
  console.error('[MIGRATE] FATAL: no migrations found to baseline.')
  process.exit(1)
}

for (const name of migrations) {
  const sqlFile = path.join('prisma', 'migrations', name, 'migration.sql')
  console.log(`[MIGRATE] Applying additive DDL for ${name} via db execute (idempotent)...`)
  const applied = run('npx', ['prisma', 'db', 'execute', '--schema', SCHEMA, '--file', sqlFile])
  if (applied !== 0) {
    console.error(`[MIGRATE] FATAL: could not apply DDL for ${name}.`)
    process.exit(1)
  }
  console.log(`[MIGRATE] Baseline history for ${name} (resolve --applied)...`)
  const resolved = run('npx', ['prisma', 'migrate', 'resolve', '--schema', SCHEMA, '--applied', name])
  if (resolved !== 0) {
    // Entry may already exist from a previous partial attempt — non-fatal.
    console.warn(`[MIGRATE] resolve for ${name} returned ${resolved} (may already be recorded) — continuing.`)
  }
}

console.log('[MIGRATE] Re-running prisma migrate deploy to confirm clean state...')
const confirm = run('npx', ['prisma', 'migrate', 'deploy', '--schema', SCHEMA])
if (confirm !== 0) {
  console.error('[MIGRATE] FATAL: migrate deploy still failing after baseline.')
  process.exit(1)
}
console.log('[MIGRATE] Migration history baselined — all migrations applied.')
applyRls()
console.log('[MIGRATE] DONE.')
process.exit(0)
