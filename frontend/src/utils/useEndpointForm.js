import { ref, computed, watch } from 'vue'
import { apiFetch, extractErrorMessage } from './api'
import { useToast } from './useToast'

/**
 * Manages endpoint probe form state, ad-hoc testing, and submission.
 */
export function useEndpointForm({ props, emit }) {
  const toast = useToast()

  const typeOptions = [
    { key: 'web', label: 'Web (HTTP/HTTPS)' },
    { key: 'icmp', label: 'Network Ping (ICMP)' },
    { key: 'tcp', label: 'TCP Port' },
  ]

  const defaultForm = () => ({
    name: '', probe_type: 'https', target: '', port: null, server_id: '', environment: 'production_core',
    interval_seconds: 60, timeout_seconds: 5, http_method: 'GET',
    expected_status: '200-299', keyword_match: '', ssl_verify: true,
    latency_threshold_ms: 1000, consecutive_threshold: 3,
  })

  const form = ref(defaultForm())
  const activeCategory = ref('web')
  const saving = ref(false)
  const testing = ref(false)
  const testResult = ref(null)
  const isEdit = computed(() => Boolean(props.probe && props.probe.id))

  watch(() => [props.isOpen, props.probe], ([open]) => {
    if (!open) return
    testResult.value = null
    if (props.probe) {
      const pt = (props.probe.probe_type || 'http').toLowerCase()
      activeCategory.value = (pt === 'http' || pt === 'https') ? 'web' : pt
      form.value = {
        name: props.probe.name || '', probe_type: pt, target: props.probe.target || '',
        port: props.probe.port ?? null, server_id: props.probe.server_id ?? '', environment: props.probe.environment ?? 'production_core',
        interval_seconds: props.probe.interval_seconds || 60, timeout_seconds: props.probe.timeout_seconds || 5,
        http_method: props.probe.http_method || 'GET', expected_status: props.probe.expected_status || '200-299',
        keyword_match: props.probe.keyword_match || '', ssl_verify: props.probe.ssl_verify !== false,
        latency_threshold_ms: props.probe.latency_threshold_ms || 1000,
        consecutive_threshold: props.probe.consecutive_threshold || 3,
      }
    } else {
      activeCategory.value = 'web'
      form.value = defaultForm()
      if (props.isScopedOperator && props.servers?.length) {
        form.value.server_id = props.servers[0].id
      }
    }
  })

  function selectType(cat) {
    activeCategory.value = cat
    testResult.value = null
    form.value.probe_type = cat === 'web'
      ? (form.value.target.startsWith('http://') ? 'http' : 'https')
      : cat
  }

  function buildPayload() {
    const payload = { ...form.value }
    if (activeCategory.value === 'web') {
      payload.probe_type = payload.target.trim().toLowerCase().startsWith('http://') ? 'http' : 'https'
      payload.port = null
    } else {
      payload.probe_type = activeCategory.value
    }
    payload.server_id = payload.server_id === '' ? null : Number(payload.server_id)
    return payload
  }

  async function runAdhocTest() {
    testing.value = true
    testResult.value = null
    try {
      const res = await apiFetch('/api/probes/test-adhoc', { method: 'POST', body: JSON.stringify(buildPayload()) })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(extractErrorMessage(data, `Probe test failed (HTTP ${res.status})`))
      testResult.value = data.result
    } catch (err) {
      toast.error(err.message)
    } finally {
      testing.value = false
    }
  }

  function closeModal() {
    testResult.value = null
    emit('close')
  }

  async function submit() {
    saving.value = true
    try {
      const url = isEdit.value ? `/api/probes/${props.probe.id}` : '/api/probes'
      const method = isEdit.value ? 'PUT' : 'POST'
      const res = await apiFetch(url, { method, body: JSON.stringify(buildPayload()) })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(extractErrorMessage(data, `Failed to save endpoint (HTTP ${res.status})`))
      toast.success(data.message || 'Endpoint saved')
      emit('saved')
      closeModal()
    } catch (err) {
      toast.error(err.message)
    } finally {
      saving.value = false
    }
  }

  function autoFillName() {
    if (form.value.name.trim()) return
    const raw = form.value.target.trim()
    if (!raw) return
    try {
      const u = new URL(/^https?:\/\//i.test(raw) ? raw : `https://${raw}`)
      if (u.hostname) form.value.name = u.hostname
    } catch {
      form.value.name = raw.split('/')[0].split(':')[0].slice(0, 100)
    }
  }

  return {
    typeOptions, form, activeCategory, saving, testing, testResult, isEdit,
    selectType, autoFillName, runAdhocTest, submit, closeModal,
  }
}
