'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { ShieldCheck, Lock, AlertTriangle, CheckCircle2 } from 'lucide-react'

type Status = {
  setupAvailable: boolean
  secretConfigured: boolean
  adminExists: boolean
  message: string
}

export default function AdminSetupWizard() {
  const [status, setStatus] = useState<Status | null>(null)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [done, setDone] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const [form, setForm] = useState({
    firstName: '',
    lastName: '',
    email: '',
    password: '',
    confirmPassword: '',
    secret: '',
  })

  useEffect(() => {
    fetch('/api/v1/admin/setup')
      .then(r => r.json())
      .then(j => setStatus(j?.data ?? null))
      .catch(() => setStatus(null))
      .finally(() => setLoading(false))
  }, [])

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }))

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setErrorMsg('')
    setSubmitting(true)
    try {
      const res = await fetch('/api/v1/admin/setup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'x-setup-secret': form.secret },
        body: JSON.stringify({
          firstName: form.firstName,
          lastName: form.lastName,
          email: form.email,
          password: form.password,
          confirmPassword: form.confirmPassword,
        }),
      })
      const j = await res.json()
      if (res.ok && j?.success) {
        setDone(true)
      } else {
        setErrorMsg(j?.error || 'Setup failed. Please try again.')
      }
    } catch {
      setErrorMsg('Network error. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  const inputCls =
    'w-full rounded-lg border border-burgundy/20 bg-white px-4 py-3 text-sm text-gray-900 placeholder-gray-400 focus:border-burgundy focus:outline-none focus:ring-2 focus:ring-burgundy/20'

  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-to-b from-[#faf6f2] to-[#f3e9e0] px-4 py-12">
      <div className="w-full max-w-md rounded-2xl border border-burgundy/15 bg-white p-8 shadow-xl">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-burgundy/10">
            {done ? <CheckCircle2 className="h-7 w-7 text-green-700" /> : <ShieldCheck className="h-7 w-7 text-burgundy" />}
          </div>
          <h1 className="text-xl font-bold text-gray-900">BANDHUN — Admin Setup</h1>
          <p className="mt-1 text-xs text-gray-500">पहली बार Super Admin खाता बनाने का एकमात्र रास्ता (One-time wizard)</p>
        </div>

        {loading && <p className="text-center text-sm text-gray-500">Checking setup status…</p>}

        {!loading && !done && !status && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            <p className="font-semibold">Setup status जाँचा नहीं जा सका</p>
            <p className="mt-1 text-xs">कृपया थोड़ी देर बाद पुनः प्रयास करें।</p>
          </div>
        )}

        {!loading && done && (
          <div className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-800">
            <p className="font-semibold">Super Admin account created.</p>
            <p className="mt-1 text-xs">
              अब आप <span className="font-mono">{form.email}</span> से लॉग इन कर सकते हैं। यह wizard अब स्थायी रूप से बंद हो गया है।
            </p>
            <Link href="/" className="mt-3 inline-block rounded-lg bg-burgundy px-4 py-2 text-xs font-semibold text-white hover:bg-burgundy/90">
              होम पर जाएँ
            </Link>
          </div>
        )}

        {!loading && !done && status && !status.setupAvailable && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
            <div className="flex items-start gap-2">
              <Lock className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-semibold">Setup unavailable</p>
                <p className="mt-1 text-xs">{status.message}</p>
              </div>
            </div>
            <Link href="/" className="mt-3 inline-block rounded-lg bg-burgundy px-4 py-2 text-xs font-semibold text-white hover:bg-burgundy/90">
              होम पर जाएँ
            </Link>
          </div>
        )}

        {!loading && !done && status && status.setupAvailable && (
          <form onSubmit={submit} className="space-y-4">
            <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-800">
              <div className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <p>
                  One-time secret (<span className="font-mono">x-setup-secret</span>) केवल सर्वर एनवायरनमेंट वेरिएबल
                  <span className="font-mono"> BANDHUN_SETUP_SECRET</span> से मैच होगा। गलत secret पर प्रयास सुरक्षा-लॉग में दर्ज होता है।
                </p>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <input className={inputCls} placeholder="नाम (Name) *" value={form.firstName} onChange={set('firstName')} required maxLength={60} />
              <input className={inputCls} placeholder="उपनाम (Last name)" value={form.lastName} onChange={set('lastName')} maxLength={60} />
            </div>
            <input className={inputCls} type="email" placeholder="ईमेल (Email) *" value={form.email} onChange={set('email')} required autoComplete="email" />
            <div>
              <input className={inputCls} type="password" placeholder="मज़बूत पासवर्ड (≥12 chars, Aa1!) *" value={form.password} onChange={set('password')} required autoComplete="new-password" />
              <p className="mt-1 text-[11px] text-gray-500">कम से कम 12 अक्षर — uppercase, lowercase, अंक और विशेष चिह्न आवश्यक</p>
            </div>
            <input className={inputCls} type="password" placeholder="पासवर्ड दोबारा (Confirm) *" value={form.confirmPassword} onChange={set('confirmPassword')} required autoComplete="new-password" />
            <input className={inputCls} type="password" placeholder="One-time setup secret *" value={form.secret} onChange={set('secret')} required autoComplete="off" />

            {errorMsg && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">{errorMsg}</div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-burgundy px-4 py-3 text-sm font-semibold text-white transition hover:bg-burgundy/90 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? 'Creating…' : 'Super Admin खाता बनाएँ'}
            </button>
            <p className="text-center text-[11px] text-gray-400">
              यह विज़ार्ड पहले सफल प्रयास के बाद स्थायी रूप से बंद हो जाता है। मौजूदा admin खाते कभी overwrite नहीं होते।
            </p>
          </form>
        )}
      </div>
    </main>
  )
}
