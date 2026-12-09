'use client'

import { useEffect, useState } from 'react'

/**
 * Returns `true` only after the component has mounted on the client.
 *
 * WHY THIS EXISTS: the app is a hash-routed SPA whose rendering depends on
 * localStorage state (user session, admin session) and `window.location.hash`.
 * During hydration the server HTML always reflects the "guest / no hash" state,
 * so reading those values in the FIRST client render produces a hydration
 * mismatch (React error #418 — "server rendered HTML didn't match the client")
 * on every page a logged-in user opens.
 *
 * Gate any session/hash-dependent rendering with `const mounted = useMounted()`
 * and treat the user as logged-out / hash-less until `mounted` is true. The
 * switch happens in a post-hydration effect, which React handles cleanly.
 */
export function useMounted(): boolean {
  const [mounted, setMounted] = useState(false)
  useEffect(() => {
    setMounted(true)
  }, [])
  return mounted
}
