// ═══════════════════════════════════════════════════════════
// ADMIN BOOTSTRAP — PERMANENTLY DISABLED (superseded).
// ───────────────────────────────────────────────────────────
// The old "first claim wins" bootstrap had no one-time secret,
// so on a fresh database ANYONE could claim Super Admin first.
// It is replaced by the secret-gated one-time wizard:
//   /admin/setup  →  POST /api/v1/admin/setup
// (requires server-only BANDHUN_SETUP_SECRET, locks forever
//  once an admin exists).
// This endpoint now NEVER creates an account.
// ═══════════════════════════════════════════════════════════

import { NextRequest } from 'next/server'
import { success, error } from '@/lib/api-response'
import { logSecurityEvent } from '@/lib/audit'

// ─── GET: status only — always locked, points to the wizard ───
export async function GET() {
  try {
    return success({
      bootstrapAvailable: false,
      message: 'Bootstrap is permanently disabled. Use the /admin/setup wizard instead.',
    })
  } catch {
    return error('Unable to check bootstrap status', 500)
  }
}

// ─── POST: always rejected — account creation is impossible here ───
export async function POST(request: NextRequest) {
  try {
    await logSecurityEvent({
      eventType: 'BOOTSTRAP_DISABLED',
      description: 'Attempt against the disabled bootstrap endpoint (superseded by /admin/setup wizard)',
      ipAddress: request.headers.get('x-forwarded-for') || 'unknown',
      userAgent: request.headers.get('user-agent') || 'unknown',
      severity: 'WARNING',
    })
    return error('Bootstrap is permanently disabled. Use the /admin/setup wizard instead.', 403)
  } catch {
    return error('Bootstrap failed', 500)
  }
}
