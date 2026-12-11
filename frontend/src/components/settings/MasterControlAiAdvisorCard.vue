<template>
  <div class="p-4 rounded-xl bg-noc-surface border border-cyan-900/40 space-y-4">
    <div class="flex items-center justify-between flex-wrap gap-3">
      <div>
        <h3 class="text-xs font-bold text-gray-200 uppercase tracking-widest flex items-center gap-2">
          <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
            <circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/>
          </svg>
          <span>AI Incident Advisor (Read-Only)</span>
        </h3>
        <p class="text-xs text-gray-400 font-mono mt-0.5">
          Centralized AI explanation for incident root causes, impacts, and ordered operator solutions. Never executes commands.
        </p>
      </div>

      <label class="inline-flex items-center gap-2 text-xs font-mono cursor-pointer select-none">
        <input
          v-model="form.enabled"
          type="checkbox"
          class="w-4 h-4 rounded border-gray-700 bg-noc-void text-cyan-500 focus:ring-cyan-500/40"
        />
        <span :class="form.enabled ? 'text-emerald-300 font-bold' : 'text-gray-400'">
          {{ form.enabled ? 'Enabled' : 'Disabled' }}
        </span>
      </label>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs font-mono">
      <div>
        <label class="block text-[11px] text-gray-400 uppercase font-bold mb-1">AI Provider</label>
        <select
          v-model="form.provider"
          @change="onProviderChange"
          class="w-full px-3 py-2 rounded bg-noc-void border border-gray-800 text-gray-200 focus:border-cyan-500 focus:outline-none"
        >
          <option value="gemini">Google Gemini API (Free Tier / Paid)</option>
          <option value="openai_compatible">OpenAI-Compatible (Groq / OpenAI / vLLM)</option>
          <option value="ollama">Ollama (Local On-Premise)</option>
        </select>
      </div>

      <div>
        <label class="block text-[11px] text-gray-400 uppercase font-bold mb-1">Model Name</label>
        <input
          v-model="form.model"
          type="text"
          placeholder="e.g. gemini-2.5-flash"
          class="w-full px-3 py-2 rounded bg-noc-void border border-gray-800 text-gray-200 focus:border-cyan-500 focus:outline-none"
        />
      </div>

      <div>
        <label class="block text-[11px] text-gray-400 uppercase font-bold mb-1">Endpoint Base URL</label>
        <input
          v-model="form.endpoint_url"
          type="text"
          placeholder="https://generativelanguage.googleapis.com/v1beta"
          class="w-full px-3 py-2 rounded bg-noc-void border border-gray-800 text-gray-200 focus:border-cyan-500 focus:outline-none"
        />
      </div>

      <div v-if="form.provider !== 'ollama'">
        <div class="flex items-center justify-between mb-1">
          <label class="text-[11px] text-gray-400 uppercase font-bold">
            API Key
            <span v-if="hasApiKey && !form.clear_api_key" class="text-emerald-400 font-normal ml-1">({{ apiKeyMasked }})</span>
          </label>
          <button
            v-if="hasApiKey"
            type="button"
            @click="toggleClearKey"
            class="text-[10px] text-amber-400 hover:text-amber-300 cursor-pointer"
          >
            {{ form.clear_api_key ? 'Keep Existing Key' : 'Clear Saved Key' }}
          </button>
        </div>
        <input
          v-model="form.api_key"
          type="password"
          autocomplete="off"
          :disabled="form.clear_api_key"
          :placeholder="hasApiKey ? 'Leave blank to keep existing key' : 'Paste provider API key'"
          class="w-full px-3 py-2 rounded bg-noc-void border border-gray-800 text-gray-200 focus:border-cyan-500 focus:outline-none disabled:opacity-40"
        />
      </div>

      <div>
        <label class="block text-[11px] text-gray-400 uppercase font-bold mb-1">Request Timeout (Seconds)</label>
        <input
          v-model.number="form.timeout_seconds"
          type="number"
          min="5"
          max="90"
          class="w-full px-3 py-2 rounded bg-noc-void border border-gray-800 text-gray-200 focus:border-cyan-500 focus:outline-none"
        />
      </div>
    </div>

    <div v-if="statusMsg" class="p-2.5 rounded border text-xs font-mono" :class="statusOk ? 'bg-emerald-950/50 border-emerald-800 text-emerald-300' : 'bg-rose-950/50 border-rose-800 text-rose-300'">
      {{ statusMsg }}
    </div>

    <div class="flex items-center justify-end gap-2 pt-1">
      <button
        type="button"
        @click="handleTest"
        :disabled="testing || saving"
        title="Verify connectivity to the configured AI provider"
        class="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 disabled:opacity-40 text-gray-200 text-xs font-mono font-bold transition cursor-pointer flex items-center gap-1.5"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
        <span>{{ testing ? 'Testing...' : 'Test Connection' }}</span>
      </button>
      <button
        type="button"
        @click="handleSave"
        :disabled="saving || testing"
        title="Save AI Incident Advisor configuration"
        class="px-3 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 disabled:opacity-40 text-white text-xs font-mono font-bold transition cursor-pointer flex items-center gap-1.5"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/></svg>
        <span>{{ saving ? 'Saving...' : 'Save AI Settings' }}</span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { apiFetch } from '../../utils/api'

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
const statusMsg = ref('')
const statusOk = ref(true)

function applyConfig(cfg) {
  if (!cfg) return
  if (cfg.provider_defaults) defaultsMap.value = cfg.provider_defaults
  form.enabled = !!cfg.enabled
  form.provider = cfg.provider || 'gemini'
  form.endpoint_url = cfg.endpoint_url || ''
  form.model = cfg.model || ''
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
      const data = await res.json()
      applyConfig(data.config)
    }
  } catch (err) {
    console.error('Failed to load AI Advisor settings:', err)
  }
}

async function parseJsonSafe(res) {
  const raw = await res.text()
  try {
    return JSON.parse(raw)
  } catch (_) {
    throw new Error(raw ? `HTTP ${res.status}: ${raw.slice(0, 140)}` : `HTTP ${res.status} error`)
  }
}

async function handleTest() {
  testing.value = true
  statusMsg.value = ''
  try {
    const res = await apiFetch('/api/settings/ai-advisor/test', {
      method: 'POST',
      body: JSON.stringify(form),
    })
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
    const res = await apiFetch('/api/settings/ai-advisor', {
      method: 'POST',
      body: JSON.stringify(form),
    })
    const data = await parseJsonSafe(res)
    if (!res.ok) throw new Error(data.detail || 'Failed to save AI settings')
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
</script>
