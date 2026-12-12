// ═══════════════════════════════════════════════════════════
// ADMIN SETUP — First-time Super Admin wizard (master spec)
// ───────────────────────────────────────────────────────────
// Security invariants:
//  1. NO predefined/hardcoded credentials anywhere.
//  2. Requires one-time secret from SERVER-ONLY env var
//     BANDHUN_SETUP_SECRET (never in client bundle, never logged).
//     Secret unset  → endpoint fail-closed (disabled).
//     Secret compared with constant-time comparison.
//  3. One-time: permanently locked once any SUPER_ADMIN exists.
//     Existing admin accounts are NEVER overwritten or deleted.
//  4. Race-condition protection: PostgreSQL advisory
//     transaction lock serializes concurrent setup attempts;
//     re-check inside the transaction + unique email constraint.
//  5. Strong password: ≥12 chars with upper/lower/digit/special.
//  6. Full audit + security-event trail.
// ═══════════════════════════════════════════════════════════

import { NextRequest } from 'next/server'
import crypto from 'node:crypto'
import { db } from '@/lib/db'
import { success, error } from '@/lib/api-response'
import { hashPassword } from '@/lib/auth'
import { logAudit, logSecurityEvent } from '@/lib/audit'
import { isValidEmail } from '@/lib/validation'

/** Constant-time equality for secrets of arbitrary length. */
function secretsMatch(a: string, b: string): boolean {
  const ha = crypto.createHash('sha256').update(a, 'utf8').digest()
  const hb = crypto.createHash('sha256').update(b, 'utf8').digest()
  return crypto.timingSafeEqual(ha, hb)
}

/** Is any SUPER_ADMIN already present (non-deleted)? */
async function adminExists(): Promise<boolean> {
  const count = await db.user.count({
    where: { role: { name: 'SUPER_ADMIN' }, status: { not: 'DELETED' } },
  })
  return count > 0
}

/** Setup secret configured on the server (boolean only — never the value). */
function secretConfigured(): boolean {
  const s = process.env.BANDHUN_SETUP_SECRET || ''
  return s.length >= 16
}

/** Strict admin-grade password: ≥12 chars, 4 character classes. */
function isValidStrongPassword(p: string): { valid: boolean; errors: string[] } {
  const errors: string[] = []
  if (p.length < 12) errors.push('Password must be at least 12 characters')
  if (!/[A-Z]/.test(p)) errors.push('Password must contain an uppercase letter')
  if (!/[a-z]/.test(p)) errors.push('Password must contain a lowercase letter')
  if (!/[0-9]/.test(p)) errors.push('Password must contain a digit')
  if (!/[^A-Za-z0-9]/.test(p)) errors.push('Password must contain a special character')
  return { valid: errors.length === 0, errors }
}

const DISPOSABLE = ['mailinator.com', 'tempmail', 'guerrillamail', '10minutemail', 'yopmail.com', 'trashmail']

// ─── GET: wizard status (safe, no secrets returned) ───
export async function GET() {
  try {
    const exists = await adminExists()
    const configured = secretConfigured()
    return success({
      setupAvailable: !exists && configured,
      secretConfigured: configured,
      adminExists: exists,
      message: exists
        ? 'Setup is complete. This wizard is permanently locked.'
        : !configured
          ? 'Setup is disabled: BANDHUN_SETUP_SECRET is not configured on the server.'
          : 'Setup available. Provide the one-time setup secret to claim the Super Admin account.',
    })
  } catch {
    return error('Unable to check setup status', 500)
  }
}

// ─── POST: claim the first Super Admin (one-time, secret-gated) ───
export async function POST(request: NextRequest) {
  const ip = request.headers.get('x-forwarded-for') || 'unknown'
  const ua = request.headers.get('user-agent') || 'unknown'
  try {
    // ─── 1. Server-only secret gate (fail-closed) ───
    const expected = process.env.BANDHUN_SETUP_SECRET || ''
    const provided = request.headers.get('x-setup-secret') || ''
    if (!secretConfigured()) {
      await logSecurityEvent({
        eventType: 'SETUP_DISABLED',
        description: 'Setup attempt while BANDHUN_SETUP_SECRET is not configured',
        ipAddress: ip,
        userAgent: ua,
        severity: 'WARNING',
      })
      return error('Setup is disabled on this server', 403)
    }
    if (!provided || !secretsMatch(provided, expected)) {
      await logSecurityEvent({
        eventType: 'SETUP_BAD_SECRET',
        description: 'Setup attempt with invalid one-time secret',
        ipAddress: ip,
        userAgent: ua,
        severity: 'CRITICAL',
      })
      return error('Invalid setup secret', 403)
    }

    // ─── 2. One-time lock (pre-check) ───
    if (await adminExists()) {
      await logSecurityEvent({
        eventType: 'SETUP_BLOCKED',
        description: 'Setup attempt while an admin already exists',
        ipAddress: ip,
        userAgent: ua,
        severity: 'WARNING',
      })
      return error('Setup is complete. This wizard is permanently locked.', 403)
    }

    // ─── 3. Validate inputs ───
    const body = await request.json().catch(() => ({}))
    const firstName = typeof body.firstName === 'string' ? body.firstName.trim().slice(0, 60) : ''
    const lastName = typeof body.lastName === 'string' ? body.lastName.trim().slice(0, 60) : ''
    const email = typeof body.email === 'string' ? body.email.trim().toLowerCase() : ''
    const password = typeof body.password === 'string' ? body.password : ''
    const confirmPassword = typeof body.confirmPassword === 'string' ? body.confirmPassword : ''

    if (!firstName) return error('Name is required', 400)
    if (!email) return error('Email is required', 400)
    if (!isValidEmail(email)) return error('Invalid email format', 400)
    const domain = email.split('@')[1] || ''
    if (DISPOSABLE.some(d => domain.includes(d))) {
      return error('Disposable email addresses are not allowed', 400)
    }
    const pwdCheck = isValidStrongPassword(password)
    if (!pwdCheck.valid) return error(pwdCheck.errors.join('. '), 400)
    if (confirmPassword && password !== confirmPassword) {
      return error('Passwords do not match', 400)
    }

    // ─── 4. Role scaffold (self-healing) ───
    let superAdminRole = await db.role.findUnique({ where: { name: 'SUPER_ADMIN' } })
    if (!superAdminRole) {
      superAdminRole = await db.role.create({
        data: { name: 'SUPER_ADMIN', displayName: 'Super Admin', level: 6, description: 'Full system access' },
      })
    }

    // ─── 5. Race-safe one-time create ───
    // Advisory transaction lock serializes concurrent claim attempts;
    // inside the transaction we re-check that no admin exists.
    const admin = await db.$transaction(async (tx) => {
      try {
        await tx.$executeRaw`SELECT pg_advisory_xact_lock(846201) /* bandhan-admin-setup */`
      } catch {
        // Non-PostgreSQL (local SQLite) — advisory lock unsupported;
        // count re-check + unique email still guard the common races.
      }
      const already = await tx.user.count({
        where: { role: { name: 'SUPER_ADMIN' }, status: { not: 'DELETED' } },
      })
      if (already > 0) throw new Error('SETUP_RACE_LOST')
      const dupe = await tx.user.findFirst({ where: { email, status: { not: 'DELETED' } } })
      if (dupe) throw new Error('SETUP_EMAIL_TAKEN')
      const passwordHash = await hashPassword(password)
      return tx.user.create({
        data: {
          email,
          passwordHash,
          status: 'ACTIVE',
          emailVerified: true,
          membershipTier: 'ELITE',
          registrationCategory: 'GENERAL',
          roleId: superAdminRole!.id,
          acceptedTerms: true,
          mustChangePassword: false,
        },
      })
    })

    await db.profile.create({
      data: {
        userId: admin.id,
        firstName,
        lastName,
        displayName: [firstName, lastName].filter(Boolean).join(' '),
      },
    })

    // ─── 6. Audit trail ───
    await logAudit({
      userId: admin.id,
      action: 'admin.setup',
      entity: 'User',
      entityId: admin.id,
      ipAddress: ip,
      userAgent: ua,
      details: { email, wizard: true, firstAdmin: true },
    })

    return success({
      message: 'Super Admin account created. You can now log in with your credentials.',
      email,
    }, 201)
  } catch (err) {
    const msg = err instanceof Error ? err.message : ''
    if (msg === 'SETUP_RACE_LOST') {
      return error('Setup is complete. This wizard is permanently locked.', 403)
    }
    if (msg === 'SETUP_EMAIL_TAKEN') {
      return error('An account with this email already exists', 409)
    }
    console.error('[ADMIN SETUP] Error:', err instanceof Error ? err.message : 'unknown')
    return error('Setup failed', 500)
  }
}
