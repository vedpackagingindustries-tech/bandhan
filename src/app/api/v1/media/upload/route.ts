import { db } from '@/lib/db'
import { success, error, serverError } from '@/lib/api-response'
import { requireAuth } from '@/lib/auth-middleware'
import { put } from '@vercel/blob'
import { NextRequest } from 'next/server'

// ═══════════════════════════════════════════════════════════════
// MEDIA UPLOAD — authenticated multipart upload (Vercel Blob or Supabase Storage).
// Security: session required, MIME whitelist, hard size cap
// (Vercel serverless body limit ≈ 4.5 MB), user-scoped pathnames.
// ═══════════════════════════════════════════════════════════════

const MAX_BYTES = 4 * 1024 * 1024 // 4 MB — Vercel request body limit safe

const MIME_WHITELIST: Record<string, { type: string; ext: string }> = {
  'image/jpeg': { type: 'IMAGE', ext: 'jpg' },
  'image/png': { type: 'IMAGE', ext: 'png' },
  'image/webp': { type: 'IMAGE', ext: 'webp' },
  'image/gif': { type: 'IMAGE', ext: 'gif' },
  'video/mp4': { type: 'VIDEO', ext: 'mp4' },
  'video/webm': { type: 'VIDEO', ext: 'webm' },
  'application/pdf': { type: 'DOCUMENT', ext: 'pdf' },
}

const VALID_CATEGORIES = ['PROFILE', 'BUSINESS', 'ADVERTISEMENT', 'DOCUMENT', 'GENERAL']

export async function POST(request: NextRequest) {
  try {
    const result = await requireAuth(request)
    if (result.error) return result.error
    const { auth } = result

    // Storage credentials: Vercel Blob (static token OR OIDC) OR Supabase
    // Storage (free tier — service key is SERVER-ONLY, never exposed).
    const hasBlob = !!process.env.BLOB_READ_WRITE_TOKEN || !!process.env.VERCEL_OIDC_TOKEN
    const SUPA_URL = process.env.NEXT_PUBLIC_SUPABASE_URL || ''
    const SUPA_KEY = process.env.SUPABASE_SERVICE_ROLE_KEY || ''
    const hasSupa = !!(SUPA_URL && SUPA_KEY)
    if (!hasBlob && !hasSupa) {
      return error('Media storage is not configured on this deployment.', 503)
    }

    let form: FormData
    try {
      form = await request.formData()
    } catch {
      return error('multipart/form-data body expected with a "file" field.', 400)
    }

    const file = form.get('file')
    if (!(file instanceof File) || file.size === 0) {
      return error('Please attach a file in the "file" field.', 400)
    }

    if (file.size > MAX_BYTES) {
      return error('File too large — maximum allowed size is 4 MB.', 413)
    }

    const mime = (file.type || '').toLowerCase()
    const spec = MIME_WHITELIST[mime]
    if (!spec) {
      return error('File type not allowed. Allowed: JPG, PNG, WEBP, GIF, MP4, WEBM, PDF.', 415)
    }

    const rawCategory = String(form.get('category') || 'GENERAL').toUpperCase()
    const category = VALID_CATEGORIES.includes(rawCategory) ? rawCategory : 'GENERAL'

    const safeBase = (file.name || `upload.${spec.ext}`)
      .replace(/[^a-zA-Z0-9._-]+/g, '-')
      .replace(/^[-.]+|[-.]+$/g, '')
      .slice(-64) || `upload.${spec.ext}`

    const pathname = `media/${auth.userId}/${Date.now()}-${safeBase}`

    let mediaUrl = ''
    if (hasBlob) {
      const blob = await put(pathname, file, {
        access: 'public',
        addRandomSuffix: true,
        contentType: mime,
      })
      mediaUrl = blob.url
    } else {
      // Supabase Storage fallback (FREE tier): bucket `bandhan-media`, public read.
      // Upload happens SERVER-SIDE with the service key — the key never
      // reaches the browser; visitors only ever receive the public object URL.
      const objectPath = `bandhan-media/${pathname}`
      const buf = Buffer.from(await file.arrayBuffer())
      const upRes = await fetch(`${SUPA_URL}/storage/v1/object/${objectPath}`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${SUPA_KEY}`,
          apikey: SUPA_KEY,
          'Content-Type': mime,
          'x-upsert': 'true',
        },
        body: new Uint8Array(buf),
      })
      if (!upRes.ok) {
        const t = await upRes.text()
        console.error('[MEDIA UPLOAD] Supabase storage failed:', upRes.status, t.slice(0, 200))
        return serverError('Upload failed. Please try again.')
      }
      mediaUrl = `${SUPA_URL}/storage/v1/object/public/${objectPath}`
    }

    const media = await db.media.create({
      data: {
        userId: auth.userId,
        category,
        type: spec.type,
        fileName: safeBase,
        fileSize: file.size,
        mimeType: mime,
        url: mediaUrl,
      },
    })

    return success({ media }, 201)
  } catch (e) {
    console.error('[MEDIA UPLOAD] Error:', e)
    return serverError('Upload failed. Please try again.')
  }
}
