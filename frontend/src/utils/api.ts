export function getAuthHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const token = localStorage.getItem('pantau_token')
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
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
  const headers = getAuthHeaders(rawHeaders)
  if (typeof options.body === 'string' && !headers['Content-Type'] && !headers['content-type']) {
    headers['Content-Type'] = 'application/json'
  }
  const res = await fetch(url, { ...options, headers })
  if (res.status === 401 && !url.includes('/api/auth/login')) {
    localStorage.removeItem('pantau_token')
  }
  return res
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
