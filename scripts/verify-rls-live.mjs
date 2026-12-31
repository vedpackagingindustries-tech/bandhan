// Read-only RLS verification against production DB (no writes).
import { PrismaClient } from '@prisma/client'
const db = new PrismaClient()
try {
  const tables = await db.$queryRawUnsafe(
    `SELECT c.relname AS t, c.relrowsecurity AS rls_on, c.relforcerowsecurity AS forced
     FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY c.relname`
  )
  const on = tables.filter(x => x.rls_on)
  console.log(`TABLES(public): ${tables.length} | RLS ENABLED: ${on.length}`)
  const policies = await db.$queryRawUnsafe(
    `SELECT tablename, policyname FROM pg_policies WHERE schemaname = 'public' ORDER BY tablename, policyname`
  )
  console.log(`POLICIES: ${policies.length}`)
  for (const p of policies) console.log(`  ${p.tablename} :: ${p.policyname}`)
  const sensitive = ['User', 'OtpVerification', 'Payment', 'AuditLog', 'SecurityEvent', 'Role', 'SystemConfiguration', 'UserSession']
  console.log('--- SENSITIVE TABLES (RLS + policy count must be 0 = deny-by-default) ---')
  for (const s of sensitive) {
    const row = tables.find(x => x.t === s)
    const pc = policies.filter(p => p.tablename === s).length
    console.log(`  ${s}: rls=${row ? row.rls_on : 'MISSING'} policies=${pc}`)
  }
} finally {
  await db.$disconnect()
}
