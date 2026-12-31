// One-off: reset SUPER_ADMIN password for the owner's own account.
// Prints ONLY email + new password. Never prints hash, DB URL or token.
import { scryptSync, randomBytes } from 'node:crypto'
import { PrismaClient } from '@prisma/client'

const EMAIL = 'vedpackagingindustries@gmail.com'

// Strong password: 17 chars, guaranteed upper/lower/digit/special, no ambiguous chars
function genPassword() {
  const U = 'ABCDEFGHJKLMNPQRSTUVWXYZ', L = 'abcdefghijkmnopqrstuvwxyz',
        D = '23456789', S = '!@#$%^&*-_=+'
  const all = U + L + D + S
  const pick = (set) => set[randomBytes(1)[0] % set.length]
  const chars = [pick(U), pick(L), pick(D), pick(S)]
  while (chars.length < 17) chars.push(pick(all))
  // shuffle (Fisher-Yates with crypto randomness)
  for (let i = chars.length - 1; i > 0; i--) {
    const j = randomBytes(4).readUInt32BE(0) % (i + 1)
    ;[chars[i], chars[j]] = [chars[j], chars[i]]
  }
  return chars.join('')
}

// EXACT same format as src/lib/auth.ts hashPassword:
// salt = randomBytes(16).hex ; key = scrypt(password, salt, 64).hex ; "salt:key"
function hashPassword(password) {
  const salt = randomBytes(16).toString('hex')
  const key = scryptSync(password, salt, 64).toString('hex')
  return `${salt}:${key}`
}

const db = new PrismaClient()
try {
  const user = await db.user.findFirst({
    where: { email: EMAIL, status: { not: 'DELETED' } },
    include: { role: true },
  })
  if (!user) { console.error('USER NOT FOUND:', EMAIL); process.exit(1) }
  const pwd = genPassword()
  await db.user.update({
    where: { id: user.id },
    data: { passwordHash: hashPassword(pwd), status: 'ACTIVE', mustChangePassword: false, emailVerified: true },
  })
  console.log('EMAIL :', EMAIL)
  console.log('ROLE  :', user.role?.name || '(none)')
  console.log('STATUS: ACTIVE')
  console.log('PASSWORD :', pwd)
} finally {
  await db.$disconnect()
}
