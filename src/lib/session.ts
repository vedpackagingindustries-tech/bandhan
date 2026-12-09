export interface SessionData {
  token: string
  user?: Record<string, unknown>
  [key: string]: unknown
}

const SESSION_KEY = 'bandhan-session'

// ─── Stable-identity cache ───
// CRITICAL: useSession() feeds getSession() into useSyncExternalStore().
// JSON.parse on every call would return a NEW object identity each time,
// making React think the store changed on every render check → infinite
// re-render loop → "Maximum update depth exceeded" (React error #185)
// → whole page crashes right after ANY successful login/register.
// We therefore cache the parsed object keyed on the raw string, so the
// returned reference is stable until localStorage actually changes.
let cachedRaw: string | null | undefined = undefined
let cachedSession: SessionData | null = null

export function getSession(): SessionData | null {
  if (typeof window === 'undefined') return null
  let raw: string | null = null
  try {
    raw = localStorage.getItem(SESSION_KEY)
  } catch {
    return null
  }
  if (raw !== cachedRaw) {
    cachedRaw = raw
    try {
      const parsed = raw ? JSON.parse(raw) : null
      cachedSession = parsed && typeof parsed === 'object' && parsed.token ? (parsed as SessionData) : null
    } catch {
      cachedSession = null
    }
  }
  return cachedSession
}

export function setSession(data: SessionData): void {
  if (typeof window === 'undefined') return
  localStorage.setItem(SESSION_KEY, JSON.stringify(data))
}

export function clearSession(): void {
  if (typeof window === 'undefined') return
  localStorage.removeItem(SESSION_KEY)
}

export function hasSession(): boolean {
  return !!getSession()?.token
}
