// BANDHAN — E2E परीक्षण-डेटा सफ़ाई (सभी @bandhan-e2e.local users)
// Usage: node scripts/e2e-cleanup.mjs
// Reads DATABASE_URL from .vercel/.env.production.local; Supabase creds from env.
import { PrismaClient } from '@prisma/client'
import { readFileSync } from 'node:fs'

function loadEnv() {
  const files = ['.vercel/.env.production.local', '.env']
  for (const f of files) {
    try {
      const text = readFileSync(f, 'utf8').replace(/^\uFEFF/, '')
      for (const line of text.split('\n')) {
        const m = line.match(/^([A-Z0-9_]+)=(.*)$/)
        if (m && !process.env[m[1]]) process.env[m[1]] = m[2].trim().replace(/^"|"$/g, '')
      }
    } catch {}
  }
}
loadEnv()

const db = new PrismaClient()
const SUPA_URL = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL || ''
const SUPA_KEY = process.env.SUPABASE_KEY || process.env.SUPABASE_SERVICE_ROLE_KEY || ''

async function deleteStorageFor(userIds) {
  if (!SUPA_URL || !SUPA_KEY || userIds.length === 0) return
  for (const uid of userIds) {
    try {
      const listRes = await fetch(`${SUPA_URL}/storage/v1/object/list/bandhan-media`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${SUPA_KEY}`, apikey: SUPA_KEY, 'Content-Type': 'application/json' },
        body: JSON.stringify({ prefix: `media/${uid}/`, limit: 100 }),
      })
      const rows = await listRes.json().catch(() => [])
      for (const r of rows) {
        if (!r?.name) continue
        await fetch(`${SUPA_URL}/storage/v1/object/bandhan-media/media/${uid}/${r.name}`, {
          method: 'DELETE',
          headers: { Authorization: `Bearer ${SUPA_KEY}`, apikey: SUPA_KEY },
        })
      }
      console.log(`  storage: media/${uid}/ → ${rows.length} object(s) removed`)
    } catch (e) {
      console.log(`  storage skip for ${uid}: ${String(e).slice(0, 80)}`)
    }
  }
}

async function main() {
  const users = await db.user.findMany({
    where: { email: { contains: '@bandhan-e2e.local' } },
    select: { id: true, email: true },
  })
  console.log(`E2E users found: ${users.length}`)
  const ids = users.map(u => u.id)
  if (ids.length === 0) return

  await deleteStorageFor(ids)

  const step = async (name, fn) => {
    try {
      const r = await fn()
      console.log(`  ${name}: ${r?.count ?? 'ok'}`)
    } catch (e) {
      console.log(`  ${name}: ERROR ${String(e).slice(0, 140)}`)
    }
  }

  await step('favourite', () => db.favourite.deleteMany({ where: { userId: { in: ids } } }))
  await step('userBlock', () => db.userBlock.deleteMany({ where: { OR: [{ blockerId: { in: ids } }, { blockedId: { in: ids } }] } }))
  await step('report', () => db.report.deleteMany({ where: { reporterId: { in: ids } } }))
  await step('connectionRequest', () => db.connectionRequest.deleteMany({ where: { OR: [{ requesterId: { in: ids } }, { ownerId: { in: ids } }] } }))
  await step('contactRequest', () => db.contactRequest.deleteMany({ where: { OR: [{ senderId: { in: ids } }, { receiverId: { in: ids } }] } }).catch(() => db.contactRequest.deleteMany({ where: { OR: [{ requesterId: { in: ids } }] } })))
  await step('jobApplication', async () => {
    const jobs = await db.job.findMany({ where: { employerId: { in: ids } }, select: { id: true } })
    return db.jobApplication.deleteMany({ where: { OR: [{ candidateId: { in: ids } }, { jobId: { in: jobs.map(j => j.id) } }] } })
  })
  await step('job', () => db.job.deleteMany({ where: { employerId: { in: ids } } }))
  await step('payment', () => db.payment.deleteMany({ where: { userId: { in: ids } } }))
  await step('moduleSubscription', () => db.moduleSubscription.deleteMany({ where: { userId: { in: ids } } }))
  await step('membership', () => db.membership.deleteMany({ where: { userId: { in: ids } } }))
  await step('notification', () => db.notification.deleteMany({ where: { userId: { in: ids } } }))
  await step('appointmentRequest', () => db.appointmentRequest.deleteMany({ where: { OR: [{ requesterId: { in: ids } }, { ownerId: { in: ids } }] } }).catch(() => ({ count: 0 })))
  await step('adImpression', () => db.adImpression.deleteMany({ where: { userId: { in: ids } } }).catch(() => ({ count: 0 })))
  await step('adClick', () => db.adClick.deleteMany({ where: { userId: { in: ids } } }).catch(() => ({ count: 0 })))
  await step('userPreference', () => db.userPreference.deleteMany({ where: { userId: { in: ids } } }).catch(() => ({ count: 0 })))
  await step('auditLog', () => db.auditLog.deleteMany({ where: { userId: { in: ids } } }))
  await step('securityEvent', () => db.securityEvent.deleteMany({ where: { userId: { in: ids } } }).catch(() => ({ count: 0 })))
  await step('loginHistory', () => db.loginHistory.deleteMany({ where: { userId: { in: ids } } }))
  await step('userSession', () => db.userSession.deleteMany({ where: { userId: { in: ids } } }))
  await step('otpVerification', () => db.otpVerification.deleteMany({ where: { OR: [{ userId: { in: ids } }, { identifier: { contains: '@bandhan-e2e.local' } }] } }))
  await step('matrimonyProfile', () => db.matrimonyProfile.deleteMany({ where: { profile: { userId: { in: ids } } } }))
  await step('business', () => db.business.deleteMany({ where: { ownerId: { in: ids } } }))
  await step('directory', () => db.directory.deleteMany({ where: { ownerId: { in: ids } } }))
  await step('media', () => db.media.deleteMany({ where: { userId: { in: ids } } }))
  await step('profile', () => db.profile.deleteMany({ where: { userId: { in: ids } } }))
  await step('user', () => db.user.deleteMany({ where: { id: { in: ids } } }))

  const left = await db.user.count({ where: { email: { contains: '@bandhan-e2e.local' } } })
  console.log(`remaining E2E users: ${left}`)
}

main().finally(() => db.$disconnect())
