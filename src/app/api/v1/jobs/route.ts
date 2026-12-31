import { db } from '@/lib/db'
import { success, error, unauthorized, forbidden, getClientInfo } from '@/lib/api-response'
import { requireAuth, requireAdmin, parsePagination, paginate } from '@/lib/auth-middleware'
import { logAudit } from '@/lib/audit'
import { checkLengths } from '@/lib/validate'
import { NextRequest } from 'next/server'

/** GET /api/v1/jobs — List ACTIVE jobs with filters */
export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url)
    const category = searchParams.get('category')
    const type = searchParams.get('type')
    const districtId = searchParams.get('districtId')
    const cityId = searchParams.get('cityId')
    const isRemote = searchParams.get('isRemote') === 'true'
    const experience = searchParams.get('experience')
    const search = searchParams.get('search')
    const isFeatured = searchParams.get('featured') === 'true'
    const { page, limit, skip } = parsePagination(searchParams)

    const where: Record<string, unknown> = { status: 'ACTIVE', expiresAt: { gte: new Date() } }
    if (category) where.category = category
    if (type) where.type = type
    if (districtId) where.districtId = districtId
    if (cityId) where.cityId = cityId
    if (isRemote) where.isRemote = true
    if (experience) where.experience = experience
    if (isFeatured) where.isFeatured = true
    if (search) where.title = { contains: search }

    const [items, total] = await Promise.all([
      db.job.findMany({
        where,
        select: {
          id: true, title: true, description: true, category: true, type: true,
          salaryMin: true, salaryMax: true, salaryCurrency: true, experience: true,
          skills: true, education: true, vacancies: true, location: true,
          isRemote: true, isFeatured: true, viewsCount: true, applicationsCount: true,
          createdAt: true, expiresAt: true,
          employer: { select: { id: true, profile: { select: { firstName: true, lastName: true, businessName: true, companyName: true } } } },
          district: { select: { id: true, name: true, nameHi: true } },
          city: { select: { id: true, name: true, nameHi: true } },
        },
        orderBy: isFeatured ? [{ isFeatured: 'desc' }, { createdAt: 'desc' }] : { createdAt: 'desc' },
        skip, take: limit,
      }),
      db.job.count({ where }),
    ])

    return success({ items, ...paginate(page, limit, total) })
  } catch (err) {
    console.error('[JOBS GET] Error:', err)
    return error('Failed to fetch jobs')
  }
}

/** POST /api/v1/jobs — Create job (EMPLOYER) */
export async function POST(request: NextRequest) {
  try {
    const result = await requireAuth(request)
    if (result.error) return result.error
    const { auth } = result

    if (auth.user.status !== 'ACTIVE') return error('Account not active', 403)
    if (auth.user.registrationCategory === 'GENERAL' && auth.user.role?.name === 'FREE_USER') {
      return error('Employer registration required to post jobs', 403)
    }

    const body = await request.json()
    const { title, description, category, type, salaryMin, salaryMax, experience,
      skills, education, vacancies, location, districtId, cityId, isRemote,
      contactEmail, contactPhone, applyUrl, expiresAt } = body

    if (!title || !description) return error('Title and description are required')

    // Length caps (e2e audit 2026-12-31)
    const capErr = checkLengths(body, [
      { key: 'title', max: 150, label: 'Job title' },
      { key: 'description', max: 5000, label: 'Job description' },
      { key: 'location', max: 150, label: 'Location' },
      { key: 'education', max: 150, label: 'Education' },
      { key: 'contactEmail', max: 200, label: 'Contact email' },
      { key: 'contactPhone', max: 20, label: 'Contact phone' },
      { key: 'applyUrl', max: 500, label: 'Apply URL' },
      { key: 'category', max: 50, label: 'Category' },
      { key: 'type', max: 50, label: 'Type' },
    ])
    if (capErr) return error(capErr, 400)

    const { ipAddress, userAgent } = getClientInfo(request)

    // salaryMin/salaryMax/experience are String columns — coerce numerics
    // (API/mobile clients) so a number never crashes Prisma with a 500.
    const salaryMinStr = salaryMin != null && salaryMin !== '' ? String(salaryMin).trim() : undefined
    const salaryMaxStr = salaryMax != null && salaryMax !== '' ? String(salaryMax).trim() : undefined
    const experienceStr = experience != null && experience !== '' ? String(experience).trim() : undefined

    const job = await db.job.create({
      data: {
        employerId: auth.userId, title, description, category: category || 'OTHER',
        type: type || 'FULL_TIME', salaryMin: salaryMinStr, salaryMax: salaryMaxStr, experience: experienceStr, skills: skills ? JSON.stringify(skills) : undefined,
        education, vacancies: vacancies || 1, location, districtId, cityId,
        isRemote: isRemote || false, contactEmail, contactPhone, applyUrl,
        // Free listing period: 5 days unless employer sets a shorter window
        expiresAt: expiresAt ? new Date(expiresAt) : new Date(Date.now() + 5 * 86400000),
      },
    })

    await logAudit({ userId: auth.userId, action: 'job.create', entity: 'Job', entityId: job.id, details: { title }, ipAddress, userAgent })
    return success({ job }, 201)
  } catch (err) {
    console.error('[JOBS POST] Error:', err)
    return error('Failed to create job', 500)
  }
}
