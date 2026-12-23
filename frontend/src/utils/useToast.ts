import { ref } from 'vue'

export type ToastType = 'info' | 'success' | 'warning' | 'error'

export interface ToastOptions {
  type?: ToastType
  title?: string
  message: unknown
  serverName?: string
  durationSecs?: number
  duration?: number
  desktop?: boolean
  onClick?: () => void
}

export interface ToastEntry {
  id: number
  type: ToastType
  title: string
  message: string
  serverName: string
  durationSecs: number
  onClick: (() => void) | null
  duration: number
  remainingMs: number
  startedAt: number
  paused: boolean
}

export interface ConfirmOptions {
  title?: string
  message?: string
  confirmText?: string
  cancelText?: string
  variant?: string
  requirePassword?: boolean
  passwordLabel?: string
  passwordPlaceholder?: string
}

const toasts = ref<ToastEntry[]>([])
let nextToastId = 1
const timers = new Map<number, ReturnType<typeof setTimeout>>()

function clearTimer(id: number) {
  const t = timers.get(id)
  if (t) {
    clearTimeout(t)
    timers.delete(id)
  }
}

function dismissToast(id: number) {
  clearTimer(id)
  toasts.value = toasts.value.filter(t => t.id !== id)
}

function startTimer(id: number, ms: number) {
  clearTimer(id)
  if (!ms || ms <= 0) return
  const item = toasts.value.find(t => t.id === id)
  if (!item) return
  item.startedAt = Date.now()
  item.remainingMs = ms
  item.paused = false
  timers.set(id, setTimeout(() => dismissToast(id), ms))
}

export function pauseToast(id: number) {
  const item = toasts.value.find(t => t.id === id)
  if (!item || item.paused || !timers.has(id)) return
  clearTimer(id)
  const elapsed = Date.now() - (item.startedAt || Date.now())
  item.remainingMs = Math.max(600, (item.remainingMs || 5000) - elapsed)
  item.paused = true
}

export function resumeToast(id: number) {
  const item = toasts.value.find(t => t.id === id)
  if (!item || !item.paused) return
  startTimer(id, item.remainingMs || 3000)
}

function defaultTitle(type: ToastType): string {
  if (type === 'success') return 'Success'
  if (type === 'error') return 'Error'
  if (type === 'warning') return 'Warning'
  return 'Notification'
}

function pushToast(optsOrMsg: ToastOptions | unknown, type: ToastType = 'info', duration = 5000): number {
  const isObj =
    typeof optsOrMsg === 'object' &&
    optsOrMsg !== null &&
    !(optsOrMsg instanceof Error) &&
    !Array.isArray(optsOrMsg) &&
    ('message' in optsOrMsg || 'title' in optsOrMsg || 'type' in optsOrMsg)
  const opts = isObj ? (optsOrMsg as ToastOptions) : null
  const tType: ToastType = opts?.type || type
  const dur = opts ? (opts.duration ?? 5500) : duration
  const id = nextToastId++
  const rawMsg = opts ? opts.message : optsOrMsg instanceof Error ? optsOrMsg.message : optsOrMsg
  const safeMsg = Array.isArray(rawMsg)
    ? rawMsg.map((x: unknown) => (typeof x === 'string' ? x : ((x as Record<string, unknown>)?.msg ? String((x as Record<string, unknown>).msg) : JSON.stringify(x)))).join('; ')
    : (typeof rawMsg === 'object' && rawMsg !== null
        ? String((rawMsg as Record<string, unknown>).msg || (rawMsg as Record<string, unknown>).message || JSON.stringify(rawMsg))
        : String(rawMsg || ''))
  const entry: ToastEntry = {
    id,
    type: tType,
    title: opts?.title || defaultTitle(tType),
    message: safeMsg,
    serverName: opts?.serverName || '',
    durationSecs: opts?.durationSecs || 0,
    onClick: typeof opts?.onClick === 'function' ? opts.onClick : null,
    duration: dur,
    remainingMs: dur,
    startedAt: Date.now(),
    paused: false,
  }
  toasts.value.push(entry)
  if (dur > 0) startTimer(id, dur)

  if (opts?.desktop && typeof window !== 'undefined' && 'Notification' in window && Notification.permission === 'granted') {
    try {
      const body = (entry.serverName ? `[${entry.serverName}] ` : '') + entry.message + (entry.durationSecs ? ` (${entry.durationSecs}s)` : '')
      const n = new Notification(entry.title, { body, tag: `pantau-notif-${id}` })
      n.onclick = () => { window.focus(); if (entry.onClick) entry.onClick(); n.close() }
      setTimeout(() => { try { n.close() } catch {} }, 5000)
    } catch {}
  }
  return id
}

export function useToast() {
  return {
    toasts,
    dismiss: dismissToast,
    pause: pauseToast,
    resume: resumeToast,
    notify: (opts: ToastOptions | unknown) => pushToast(opts),
    info: (msg: unknown, dur?: number) => pushToast(msg, 'info', dur ?? 4500),
    success: (msg: unknown, dur?: number) => pushToast(msg, 'success', dur ?? 4500),
    warning: (msg: unknown, dur?: number) => pushToast(msg, 'warning', dur ?? 5000),
    error: (msg: unknown, dur?: number) => pushToast(msg, 'error', dur ?? 5500),
  }
}

const confirmState = ref({
  isOpen: false,
  title: 'Confirm Action',
  message: '',
  confirmText: 'Confirm',
  cancelText: 'Cancel',
  variant: 'primary',
  requirePassword: false,
  passwordLabel: 'Account Password',
  passwordPlaceholder: 'Enter your password to confirm',
})

let activeResolve: ((result: unknown) => void) | null = null

export function confirmAction(opts: ConfirmOptions = {}): Promise<unknown> {
  if (activeResolve) {
    const prev = activeResolve
    activeResolve = null
    prev(false)
  }
  return new Promise((resolve) => {
    activeResolve = resolve
    confirmState.value = {
      isOpen: true,
      title: opts.title || 'Confirm Action',
      message: opts.message || '',
      confirmText: opts.confirmText || 'Confirm',
      cancelText: opts.cancelText || 'Cancel',
      variant: opts.variant || 'primary',
      requirePassword: Boolean(opts.requirePassword),
      passwordLabel: opts.passwordLabel || 'Account Password',
      passwordPlaceholder: opts.passwordPlaceholder || 'Enter your password to confirm',
    }
  })
}

export function resolveConfirm(result: unknown) {
  confirmState.value.isOpen = false
  const fn = activeResolve
  activeResolve = null
  if (fn) fn(result)
}

export function useConfirmState() {
  return confirmState
}
