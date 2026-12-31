// BANDHUN — server-side input sanity helpers
// Added by the 2026-12-31 full E2E audit: guest-level probes proved that
// user-facing create endpoints accepted multi-megabyte field values (a 1.1 MB
// directory name was stored successfully) and matrimony profiles accepted any
// string as a birth date (no age floor). These helpers give every write route
// one uniform guard. They are intentionally tiny and dependency-free.

export type FieldCap = { key: string; max: number; required?: boolean; label?: string }

/**
 * Returns an error message string if any field violates its cap, else null.
 * Non-string values are ignored (routes handle their own typing); only
 * string values can overflow.
 */
export function checkLengths(body: Record<string, unknown>, caps: FieldCap[]): string | null {
  for (const c of caps) {
    const v = body[c.key]
    if (v === undefined || v === null || v === '') {
      if (c.required) return `${c.label || c.key} is required`
      continue
    }
    if (typeof v !== 'string') continue
    if (v.length > c.max) {
      return `${c.label || c.key} is too long (max ${c.max} characters)`
    }
    if (c.required && v.trim() === '') {
      return `${c.label || c.key} is required`
    }
  }
  return null
}

/** Parse a birth date string; null when unparseable. Accepts YYYY-MM-DD. */
export function parseBirthDate(dob: unknown): Date | null {
  if (typeof dob !== 'string') return null
  const m = dob.trim().match(/^(\d{4})-(\d{2})-(\d{2})$/)
  if (!m) return null
  const d = new Date(`${m[1]}-${m[2]}-${m[3]}T00:00:00Z`)
  if (Number.isNaN(d.getTime())) return null
  // sanity window: 1900-01-01 .. today
  if (d.getTime() < Date.UTC(1900, 0, 1)) return null
  if (d.getTime() > Date.now()) return null
  return d
}

/** Age in whole years at UTC. */
export function ageYears(dob: Date, at: Date = new Date()): number {
  let age = at.getUTCFullYear() - dob.getUTCFullYear()
  const beforeBirthday =
    at.getUTCMonth() < dob.getUTCMonth() ||
    (at.getUTCMonth() === dob.getUTCMonth() && at.getUTCDate() < dob.getUTCDate())
  if (beforeBirthday) age -= 1
  return age
}

/**
 * Matrimony gate: a provided dateOfBirth must be a real date in the past and
 * the member must be at least MIN_AGE (18). Empty/absent DOB is allowed here
 * (profile can be completed later) — callers decide if DOB is mandatory.
 */
export function validateDateOfBirth(dob: unknown, minAge = 18): string | null {
  if (dob === undefined || dob === null || dob === '') return null
  const d = parseBirthDate(dob)
  if (!d) return 'dateOfBirth must be a valid date in YYYY-MM-DD format'
  if (ageYears(d) < minAge) return `Minimum age for matrimony profiles is ${minAge} years`
  return null
}
