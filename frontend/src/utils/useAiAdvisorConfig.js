import { ref, reactive, computed, onMounted } from 'vue'
import { apiFetch } from './api'

const PRESET_MODELS = {
  gemini: ['gemini-2.5-flash', 'gemini-2.5-flash-lite', 'gemini-3-flash-preview', 'gemini-2.5-pro'],
  openai_compatible: ['llama-3.3-70b-versatile', 'llama-3.1-8b-instant', 'gpt-4o-mini'],
  ollama: ['llama3.1:8b', 'qwen2.5:7b', 'gemma2:9b'],
}

function formatDetailError(detail, fallback) {
  if (!detail) return fallback
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const msgs = detail.map(d => (d?.msg ? `${(d.loc || []).slice(-1)[0] || 'field'}: ${d.msg}` : JSON.stringify(d))).filter(Boolean)
    return msgs.join('; ') || fallback
  }
  return detail.message || JSON.stringify(detail)
}

async function parseJsonSafe(res) {
  const raw = await res.text()
  try {
    return JSON.parse(raw)
  } catch (_) {
    throw new Error(raw ? `HTTP ${res.status}: ${raw.slice(0, 140)}` : `HTTP ${res.status} error`)
  }
}

export function useAiAdvisorConfig() {
  const defaultsMap = ref({
    gemini: { endpoint_url: 'https://generativelanguage.googleapis.com/v1beta', model: 'gemini-2.5-flash' },
    openai_compatible: { endpoint_url: 'https://api.groq.com/openai/v1', model: 'llama-3.3-70b-versatile' },
    ollama: { endpoint_url: 'http://127.0.0.1:11434', model: 'llama3.1:8b' },
  })

  const form = reactive({
    enabled: false,
    provider: 'gemini',
    endpoint_url: defaultsMap.value.gemini.endpoint_url,
    model: defaultsMap.value.gemini.model,
    api_key: '',
    clear_api_key: false,
    timeout_seconds: 25,
  })

  const hasApiKey = ref(false)
  const apiKeyMasked = ref('')
  const saving = ref(false)
  const testing = ref(false)
  const fetchingModels = ref(false)
  const fetchedModels = ref([])
  const useCustomModel = ref(false)
  const statusMsg = ref('')
  const statusOk = ref(true)

  const modelOptions = computed(() => {
    const base = fetchedModels.value.length ? fetchedModels.value : (PRESET_MODELS[form.provider] || [])
    const merged = new Set(base)
    if (form.model && !useCustomModel.value) merged.add(form.model)
    return Array.from(merged)
  })

  const selectedModelOption = computed({
    get: () => (useCustomModel.value ? '__custom__' : form.model),
    set: (val) => {
      if (val === '__custom__') {
        useCustomModel.value = true
      } else {
        useCustomModel.value = false
        form.model = val
      }
    },
  })

  function applyConfig(cfg) {
    if (!cfg) return
    if (cfg.provider_defaults) defaultsMap.value = cfg.provider_defaults
    form.enabled = !!cfg.enabled
    form.provider = cfg.provider || 'gemini'
    form.endpoint_url = cfg.endpoint_url || ''
    form.model = cfg.model || ''
    useCustomModel.value = false
    form.timeout_seconds = cfg.timeout_seconds || 25
    form.api_key = ''
    form.clear_api_key = false
    hasApiKey.value = !!cfg.has_api_key
    apiKeyMasked.value = cfg.api_key_masked || ''
  }

  function onProviderChange() {
    const def = defaultsMap.value[form.provider]
    if (def) {
      form.endpoint_url = def.endpoint_url
      form.model = def.model
    }
    fetchedModels.value = []
    useCustomModel.value = false
    form.clear_api_key = false
    statusMsg.value = ''
  }

  function toggleClearKey() {
    form.clear_api_key = !form.clear_api_key
    if (form.clear_api_key) form.api_key = ''
  }

  async function loadConfig() {
    try {
      const res = await apiFetch('/api/settings/ai-advisor')
      if (res.ok) {
        const cfg = (await parseJsonSafe(res)).config
        applyConfig(cfg)
        if (cfg && (cfg.has_api_key || cfg.provider === 'ollama')) {
          await handleFetchModels(true)
        }
      }
    } catch (err) {
      console.error('Failed to load AI Advisor settings:', err)
    }
  }

  async function handleFetchModels(silent = false) {
    fetchingModels.value = true
    if (!silent) statusMsg.value = ''
    try {
      const res = await apiFetch('/api/settings/ai-advisor/models', { method: 'POST', body: JSON.stringify(form) })
      const data = await parseJsonSafe(res)
      if (data.ok && Array.isArray(data.models) && data.models.length) {
        fetchedModels.value = data.models
        if (!data.models.includes(form.model)) form.model = data.models[0]
        useCustomModel.value = false
      }
      if (!silent) {
        statusOk.value = !!data.ok
        statusMsg.value = data.message || 'Model list updated.'
      }
    } catch (err) {
      if (!silent) {
        statusOk.value = false
        statusMsg.value = err.message || 'Failed to fetch models.'
      }
    } finally {
      fetchingModels.value = false
    }
  }

  async function handleTest() {
    testing.value = true
    statusMsg.value = ''
    try {
      const res = await apiFetch('/api/settings/ai-advisor/test', { method: 'POST', body: JSON.stringify(form) })
      const data = await parseJsonSafe(res)
      statusOk.value = !!data.ok
      statusMsg.value = data.message || (data.ok ? 'Connection succeeded.' : 'Connection failed.')
    } catch (err) {
      statusOk.value = false
      statusMsg.value = err.message || 'Connection test failed.'
    } finally {
      testing.value = false
    }
  }

  async function handleSave() {
    saving.value = true
    statusMsg.value = ''
    try {
      const res = await apiFetch('/api/settings/ai-advisor', { method: 'POST', body: JSON.stringify(form) })
      const data = await parseJsonSafe(res)
      if (!res.ok) throw new Error(formatDetailError(data.detail, 'Failed to save AI settings'))
      applyConfig(data.config)
      statusOk.value = true
      statusMsg.value = 'AI Incident Advisor settings saved.'
    } catch (err) {
      statusOk.value = false
      statusMsg.value = err.message || 'Failed to save AI settings.'
    } finally {
      saving.value = false
    }
  }

  onMounted(loadConfig)

  return {
    form, hasApiKey, apiKeyMasked, saving, testing, fetchingModels,
    useCustomModel, statusMsg, statusOk, modelOptions, selectedModelOption,
    onProviderChange, toggleClearKey, handleFetchModels, handleTest, handleSave,
  }
}
