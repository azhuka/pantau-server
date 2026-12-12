import { ref } from 'vue'
import { apiFetch } from './api'

/**
 * Shared state and runner for read-only AI Advisory modals (Host Health, Log Analysis, Assets Briefing).
 */
export function useAiAdvisoryModal() {
  const isOpen = ref(false)
  const loading = ref(false)
  const errorMsg = ref('')
  const analysis = ref(null)
  const metaLabel = ref('')

  async function runRequest(url, body = null) {
    isOpen.value = true
    loading.value = true
    errorMsg.value = ''
    try {
      const opts = { method: 'POST' }
      if (body !== null) {
        opts.body = JSON.stringify(body)
      }
      const res = await apiFetch(url, opts)
      const raw = await res.text()
      let data
      try {
        data = JSON.parse(raw)
      } catch (_) {
        throw new Error(raw ? `HTTP ${res.status}: ${raw.slice(0, 140)}` : `HTTP ${res.status} error`)
      }
      if (!res.ok) throw new Error(data.detail || 'AI request failed')
      analysis.value = data.analysis
      metaLabel.value = `${data.provider}/${data.model}${data.cached ? ' • cached' : ''}`
    } catch (err) {
      errorMsg.value = err.message || 'Failed to run AI advisory.'
    } finally {
      loading.value = false
    }
  }

  function closeModal() {
    isOpen.value = false
  }

  return {
    isOpen,
    loading,
    errorMsg,
    analysis,
    metaLabel,
    runRequest,
    closeModal,
  }
}
