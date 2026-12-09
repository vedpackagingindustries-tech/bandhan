import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export type Locale = 'en' | 'hi'

interface LanguageState {
  locale: Locale
  setLocale: (locale: Locale) => void
}

/**
 * HYDRATION SAFETY (skipHydration):
 * The server always renders with locale 'en'. If a visitor chose Hindi,
 * zustand's default synchronous rehydration from localStorage would flip the
 * locale BEFORE the first client render → server HTML (English) vs client
 * HTML (Hindi) mismatch → React error #418 on every page.
 * With skipHydration the store stays 'en' during hydration; the app calls
 * useLanguageStore.persist.rehydrate() in a mount effect (src/app/page.tsx),
 * so the language switch happens safely AFTER hydration.
 */
export const useLanguageStore = create<LanguageState>()(
  persist(
    (set) => ({
      locale: 'en',
      setLocale: (locale) => set({ locale }),
    }),
    {
      name: 'bandhan-language',
      skipHydration: true,
    }
  )
)
