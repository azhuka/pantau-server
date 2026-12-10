import { ref } from 'vue'
import { apiFetch } from './api'

const DEFAULT_THRESHOLDS = {
  cpu_warn: 85.0,
  cpu_average: 90.0,
  cpu_danger: 95.0,
  ram_warn: 85.0,
  ram_average: 90.0,
  ram_danger: 95.0,
  disk_warn: 90.0,
  disk_average: 92.5,
  disk_danger: 95.0,
  swap_warn: 80.0,
  swap_average: 86.0,
  swap_danger: 92.0,
}

const thresholds = ref({ ...DEFAULT_THRESHOLDS })
let loaded = false
let pending = null

export function setThresholds(next) {
  if (next && typeof next === 'object') {
    thresholds.value = { ...DEFAULT_THRESHOLDS, ...next }
    loaded = true
  }
}

export async function loadThresholds(force = false) {
  if (loaded && !force) return thresholds.value
  if (pending && !force) return pending
  pending = (async () => {
    try {
      const res = await apiFetch('/api/problems/thresholds')
      if (res.ok) {
        const data = await res.json()
        if (data?.thresholds) setThresholds(data.thresholds)
      }
    } catch {
      // Keep defaults when unauthenticated or offline
    } finally {
      pending = null
    }
    return thresholds.value
  })()
  return pending
}

export function useThresholds() {
  return { thresholds, loadThresholds, setThresholds }
}
