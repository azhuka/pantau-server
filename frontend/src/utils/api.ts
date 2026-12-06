export function getCsrfToken(): string {
  const match = document.cookie.match(/(?:^|;\s*)pantau_csrf=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

export function getAuthHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const csrf = getCsrfToken()
  return {
    ...(csrf ? { 'X-CSRF-Token': csrf } : {}),
    ...extra,
  }
}

export function extractErrorMessage(data: unknown, fallback = 'Request failed'): string {
  if (!data || typeof data !== 'object') return fallback
  const rec = data as Record<string, unknown>
  const d = rec.detail ?? rec.error ?? rec.message
  if (!d) return fallback
  if (typeof d === 'string') return d
  if (Array.isArray(d)) {
    return (
      d
        .map((item) => {
          if (typeof item === 'string') return item
          if (item && typeof item === 'object' && 'msg' in item) return String((item as Record<string, unknown>).msg)
          return JSON.stringify(item)
        })
        .join('; ') || fallback
    )
  }
  if (typeof d === 'object') {
    const obj = d as Record<string, unknown>
    return String(obj.msg || obj.message || JSON.stringify(d))
  }
  return String(d)
}

export async function apiFetch(url: string, options: RequestInit = {}): Promise<Response> {
  const rawHeaders = (options.headers && typeof options.headers === 'object' && !Array.isArray(options.headers))
    ? (options.headers as Record<string, string>)
    : {}
  const method = (options.method || 'GET').toUpperCase()
  const isMutating = method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS'
  const headers = isMutating ? getAuthHeaders(rawHeaders) : { ...rawHeaders }
  if (typeof options.body === 'string' && !headers['Content-Type'] && !headers['content-type']) {
    headers['Content-Type'] = 'application/json'
  }
  return fetch(url, { ...options, credentials: 'include', headers })
}

export async function apiJson<T = Record<string, unknown>>(url: string, options: RequestInit = {}): Promise<T> {
  const res = await apiFetch(url, options)
  const ct = res.headers.get('content-type') || ''
  if (!ct.includes('application/json')) {
    throw new Error(`Unexpected response HTTP ${res.status}`)
  }
  const data = (await res.json()) as T
  if (!res.ok) {
    throw new Error(extractErrorMessage(data, `Request failed (${res.status})`))
  }
  return data
}
