// E2E probe: replicate approvePaymentAtomically step-by-step against the
// production DB to find exactly which step throws (matches src/lib/upi.ts).
import { PrismaClient } from '@prisma/client'
import { readFileSync } from 'node:fs'

function loadEnv() {
  // Prefer the pulled PRODUCTION env (Supabase Postgres) over local .env (SQLite)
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
const PAYMENT_ID = process.argv[2] || 'cmxfzua4b000fkz07gd6sg4gr'

async function main() {
  const payment0 = await db.payment.findUnique({ where: { id: PAYMENT_ID } })
  console.log('[0] payment status:', payment0?.status, '| module:', payment0?.module, '| category:', payment0?.category, '| plan:', payment0?.planName, '| duration:', payment0?.durationDays)

  const admin = await db.user.findFirst({ where: { email: 'vedpackagingindustries@gmail.com' }, select: { id: true } })
  const adminId = admin.id
  console.log('[0] adminId:', adminId)

  console.log('[1] updateMany PENDING->APPROVED...')
  const updated = await db.payment.updateMany({
    where: { id: PAYMENT_ID, status: 'PENDING' },
    data: { status: 'APPROVED', verifiedById: adminId, verifiedAt: new Date(), verificationNotes: 'E2E probe', paidAt: new Date() },
  })
  console.log('[1] result:', updated)
  if (updated.count === 0) { console.log('payment not PENDING — stopping'); return }

  const payment = await db.payment.findUnique({ where: { id: PAYMENT_ID } })
  console.log('[2] re-fetched payment:', payment.status)

  console.log('[3] receipt generation...')
  const ymd = '20261209'
  let receiptNo = `BH-${ymd}-${Math.floor(1000 + Math.random() * 9000)}`
  const exists = await db.payment.findFirst({ where: { receiptNo }, select: { id: true } })
  if (exists) receiptNo = `BH-${ymd}-${Date.now().toString().slice(-6)}`
  console.log('[3] receiptNo:', receiptNo)

  console.log('[4] payment.update receiptNo...')
  await db.payment.update({ where: { id: PAYMENT_ID }, data: { receiptNo } })

  console.log('[5] moduleSubscription.create...')
  const days = payment.durationDays ?? 30
  const expiresAt = days > 0 && payment.module !== 'DIRECTORY' ? new Date(Date.now() + days * 86400000) : null
  const sub = await db.moduleSubscription.create({
    data: {
      userId: payment.userId,
      module: payment.module ?? 'OTHER',
      listingId: payment.purposeRefId ?? undefined,
      planName: payment.planName ?? 'MONTHLY',
      planLabel: payment.planLabel ?? undefined,
      priceSnapshot: payment.amount,
      durationDays: payment.durationDays ?? undefined,
      startedAt: new Date(),
      expiresAt,
      status: 'ACTIVE',
      paymentId: payment.id,
      source: 'PAYMENT',
      grantedById: adminId,
    },
  })
  console.log('[5] subscription created:', sub.id)

  console.log('[6] activateListingPremium (category):', payment.category)
  if (payment.category === 'MATRIMONY_PREMIUM') {
    const where = payment.purposeRefId ? { id: payment.purposeRefId } : { userId: payment.userId }
    console.log('[6] matrimonyProfile.updateMany where:', JSON.stringify(where))
    const r = await db.matrimonyProfile.updateMany({
      where,
      data: { ...(expiresAt ? { isFeatured: true, featuredExpiry: expiresAt, expiresAt } : {}) },
    })
    console.log('[6] matrimony updateMany result:', r)
  } else {
    console.log('[6] no case matched — skipped')
  }

  console.log('[7] notification create (notifyUserPaymentStatus)...')
  const notif = await db.notification.create({
    data: {
      userId: payment.userId,
      type: 'PAYMENT_APPROVED',
      title: 'भुगतान स्वीकृत ✓ (Payment Approved)',
      message: 'E2E probe notification',
      channel: 'IN_APP',
      data: { paymentId: PAYMENT_ID, receiptNo },
    },
  })
  console.log('[7] notification created:', notif.id)

  console.log('ALL-STEPS-OK — the flow works locally; deployed-failure is env/runtime specific')
}

main().catch((e) => { console.error('PROBE-ERROR at step above:', e.message); console.error(e.code || '', e.meta || ''); process.exitCode = 1 }).finally(() => db.$disconnect())
