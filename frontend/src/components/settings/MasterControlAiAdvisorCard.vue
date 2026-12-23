<template>
  <div class="p-4 rounded-xl bg-noc-surface border border-cyan-900/40 space-y-4">
    <div class="flex items-center justify-between flex-wrap gap-3">
      <div>
        <h3 class="text-xs font-bold text-gray-200 uppercase tracking-widest flex items-center gap-2">
          <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
            <circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/>
          </svg>
          <span>AI Advisor</span>
        </h3>
        <p class="text-xs text-gray-400 font-mono mt-0.5">
          • Advisory mode only — provides action suggestions and remediation steps.
        </p>
      </div>

      <label class="inline-flex items-center gap-2 text-xs font-mono cursor-pointer select-none">
        <input
          v-model="form.enabled"
          type="checkbox"
          class="w-4 h-4 rounded border-gray-700 bg-noc-void text-cyan-500 focus:ring-cyan-500/40"
        />
        <span :class="form.enabled ? 'text-emerald-300 font-bold' : 'text-gray-300'">
          Enable AI Advisor
        </span>
      </label>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs font-mono">
      <div>
        <label class="block text-[11px] text-gray-400 uppercase font-bold mb-1">AI Provider</label>
        <NocSelect
          :model-value="form.provider"
          @update:model-value="(val) => { form.provider = val; onProviderChange() }"
          full-width
          size="md"
          aria-label="AI Provider"
          :options="[
            { value: 'gemini', label: 'Google Gemini API (Free Tier / Paid)' },
            { value: 'openai_compatible', label: 'OpenAI-Compatible (Groq / OpenAI / vLLM)' },
            { value: 'ollama', label: 'Ollama (Local On-Premise)' },
          ]"
        />
      </div>

      <div>
        <div class="flex items-center justify-between mb-1">
          <label class="text-[11px] text-gray-400 uppercase font-bold">Model Name</label>
          <button
            type="button"
            @click="handleFetchModels(false)"
            :disabled="fetchingModels || testing || saving"
            title="Fetch available models from provider API"
            class="text-[10px] text-cyan-400 hover:text-cyan-300 disabled:opacity-40 font-bold cursor-pointer"
          >
            {{ fetchingModels ? 'Fetching...' : 'Fetch Models' }}
          </button>
        </div>
        <NocSelect
          :model-value="selectedModelOption"
          @update:model-value="(val) => { selectedModelOption = val; statusMsg = '' }"
          full-width
          size="md"
          aria-label="Model Name"
          :options="modelSelectOptions"
        />
        <input
          v-if="useCustomModel"
          v-model="form.model"
          type="text"
          placeholder="Enter custom model ID"
          class="w-full mt-1.5 px-3 py-2 rounded bg-noc-void border border-gray-800 text-gray-200 focus:border-cyan-500 focus:outline-none"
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
          max="300"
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
        title="Save AI Advisor configuration"
        class="px-3 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 disabled:opacity-40 text-white text-xs font-mono font-bold transition cursor-pointer flex items-center gap-1.5"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/></svg>
        <span>{{ saving ? 'Saving...' : 'Save AI Settings' }}</span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useAiAdvisorConfig } from '../../utils/useAiAdvisorConfig'
import NocSelect from '../common/NocSelect.vue'

const {
  form, hasApiKey, apiKeyMasked, saving, testing, fetchingModels,
  useCustomModel, statusMsg, statusOk, modelOptions, selectedModelOption,
  onProviderChange, toggleClearKey, handleFetchModels, handleTest, handleSave,
} = useAiAdvisorConfig()

const modelSelectOptions = computed(() => [
  ...(modelOptions.value || []).map((m) => ({ value: m, label: m })),
  { value: '__custom__', label: 'Custom model ID...' },
])
</script>
