const SOUND_STORAGE_KEY = 'pantau_sound_alert_enabled'

export function isSoundAlertEnabled(): boolean {
  try {
    const raw = localStorage.getItem(SOUND_STORAGE_KEY)
    return raw === null ? true : raw === '1'
  } catch {
    return true
  }
}

export function setSoundAlertEnabled(enabled: boolean): void {
  try {
    localStorage.setItem(SOUND_STORAGE_KEY, enabled ? '1' : '0')
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

/**
 * Play a short synthesized NOC alert tone using Web Audio API.
 */
export function playNotificationSound(priority: 'important' | 'normal' = 'normal'): void {
  if (typeof window === 'undefined') return
  const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
  if (!AudioCtx) return

  try {
    const ctx = new AudioCtx()
    const now = ctx.currentTime
    const freqs = priority === 'important' ? [880, 1174.66] : [659.25]

    freqs.forEach((freq, idx) => {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      const start = now + idx * 0.12
      osc.type = 'sine'
      osc.frequency.setValueAtTime(freq, start)
      gain.gain.setValueAtTime(0.001, start)
      gain.gain.exponentialRampToValueAtTime(0.12, start + 0.02)
      gain.gain.exponentialRampToValueAtTime(0.001, start + 0.16)
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.start(start)
      osc.stop(start + 0.17)
    })

    setTimeout(() => {
      ctx.close().catch(() => {})
    }, 500)
  } catch {
    // Ignore autoplay-policy blocks before user interaction
  }
}
