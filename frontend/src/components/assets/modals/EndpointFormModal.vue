<template>
  <div v-if="isOpen" class="fixed inset-0 z-[100000] bg-black/75 flex items-center justify-center p-4" @keydown.esc="closeModal">
    <div class="noc-panel rounded-xl max-w-3xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-noc-border-strong bg-noc-surface text-noc-text overflow-hidden">
      <div class="flex items-center justify-between border-b border-noc-border px-5 py-3.5 shrink-0 bg-noc-surface">
        <h3 class="text-xs font-bold text-noc-accent uppercase tracking-wider">
          {{ isEdit ? 'Edit Endpoint' : 'Add Endpoint' }}
        </h3>
        <button type="button" @click="closeModal" class="p-1.5 text-noc-muted hover:text-noc-text rounded-md hover:bg-noc-card transition-colors cursor-pointer" title="Close" aria-label="Close">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>

      <form @submit.prevent="submit" class="flex flex-col flex-1 min-h-0">
        <div class="p-5 space-y-4 text-xs overflow-y-auto flex-1">
          <!-- Protocol Selector -->
          <div>
            <label class="block text-gray-400 font-bold mb-1.5 uppercase">Probe Type</label>
            <div class="grid grid-cols-3 gap-2">
              <button
                v-for="opt in typeOptions"
                :key="opt.key"
                type="button"
                @click="selectType(opt.key)"
                class="px-3 py-2 rounded border text-left transition cursor-pointer flex items-center gap-2"
                :class="activeCategory === opt.key ? 'bg-cyan-950/70 border-cyan-500 text-cyan-200 font-bold' : 'bg-noc-surface border-gray-800 text-gray-400 hover:border-gray-700 hover:text-gray-200'"
              >
                <span class="w-2 h-2 rounded-full shrink-0" :class="activeCategory === opt.key ? 'bg-cyan-400' : 'bg-gray-600'"></span>
                <span>{{ opt.label }}</span>
              </button>
            </div>
          </div>

          <!-- Name & Environment -->
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="block text-gray-400 font-bold mb-1">Endpoint Name *</label>
              <input v-model="form.name" required maxlength="100" placeholder="e.g. Main Portal API, Core Router" class="w-full bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-100 focus:border-cyan-500 focus:outline-none" />
            </div>
            <div>
              <label class="block text-gray-400 font-bold mb-1">Environment &amp; Criticality</label>
              <NocSelect
                v-model="form.tier"
                full-width
                size="md"
                aria-label="Environment & Criticality"
                :options="[
                  { value: 1, label: 'Production (Crucial / Core)' },
                  { value: 3, label: 'Production (Standard / Supporting)' },
                  { value: 2, label: 'Non-Production (Staging / Test)' },
                ]"
              />
            </div>
          </div>

          <!-- Target & Linked Host -->
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="block text-gray-400 font-bold mb-1">
                {{ activeCategory === 'web' ? 'Target URL *' : 'Target Host / IP *' }}
              </label>
              <input
                v-model="form.target"
                @blur="autoFillName"
                required
                :placeholder="activeCategory === 'web' ? 'https://example.com or http://172.30.1.10:8080' : 'e.g. 172.30.1.1 or db.internal'"
                class="w-full bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-100 focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <div>
              <label class="block text-gray-400 font-bold mb-1">
                Linked Host {{ isScopedOperator ? '*' : '(Optional)' }}
              </label>
              <NocSelect
                v-model="form.server_id"
                full-width
                size="md"
                aria-label="Linked Host"
                placeholder="-- Select Host --"
                :options="hostOptions"
              />
            </div>
          </div>

          <!-- TCP Port -->
          <div v-if="activeCategory === 'tcp'" class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="block text-gray-400 font-bold mb-1">TCP Port *</label>
              <input v-model.number="form.port" type="number" min="1" max="65535" required placeholder="e.g. 3306, 5432, 443" class="w-full bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-100 focus:border-cyan-500 focus:outline-none" />
            </div>
          </div>

          <!-- Advanced Settings -->
          <details class="border border-gray-800 rounded-lg p-3 bg-noc-surface/60">
            <summary class="cursor-pointer text-cyan-300 font-bold select-none">Advanced Settings (Optional)</summary>
            <div class="mt-3 space-y-3">
              <div v-if="activeCategory === 'web'" class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label class="block text-gray-400 font-bold mb-1">HTTP Method</label>
                  <NocSelect
                    v-model="form.http_method"
                    full-width
                    size="md"
                    aria-label="HTTP Method"
                    :options="[
                      { value: 'GET', label: 'GET' },
                      { value: 'HEAD', label: 'HEAD' },
                      { value: 'POST', label: 'POST' },
                    ]"
                  />
                </div>
                <div>
                  <label class="block text-gray-400 font-bold mb-1">Expected Status</label>
                  <input v-model="form.expected_status" placeholder="200-299" class="w-full bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
                </div>
                <div>
                  <label class="block text-gray-400 font-bold mb-1">Keyword Match (Optional)</label>
                  <input v-model="form.keyword_match" placeholder="Required text in response body" class="w-full bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
                </div>
                <div class="flex items-end pb-1.5">
                  <label class="flex items-center gap-2 text-gray-300 cursor-pointer">
                    <input type="checkbox" v-model="form.ssl_verify" class="accent-cyan-500" />
                    <span>Verify TLS / SSL Certificate</span>
                  </label>
                </div>
              </div>

              <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div>
                  <label class="block text-gray-400 font-bold mb-1">Interval (sec)</label>
                  <input v-model.number="form.interval_seconds" type="number" min="10" max="3600" class="w-full bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
                </div>
                <div>
                  <label class="block text-gray-400 font-bold mb-1">Timeout (sec)</label>
                  <input v-model.number="form.timeout_seconds" type="number" min="1" max="30" class="w-full bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
                </div>
                <div>
                  <label class="block text-gray-400 font-bold mb-1">Latency Warn (ms)</label>
                  <input v-model.number="form.latency_threshold_ms" type="number" min="50" max="30000" class="w-full bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
                </div>
                <div>
                  <label class="block text-gray-400 font-bold mb-1">Fail Threshold</label>
                  <input v-model.number="form.consecutive_threshold" type="number" min="1" max="10" class="w-full bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
                </div>
              </div>
            </div>
          </details>

          <!-- Ad-hoc Test Result -->
          <div
            v-if="testResult"
            class="p-2.5 rounded border text-xs flex items-center justify-between gap-2"
            :class="testResult.status === 'up' ? 'bg-emerald-950/40 border-emerald-700/60 text-emerald-300' : (testResult.status === 'degraded' ? 'bg-amber-950/40 border-amber-700/60 text-amber-300' : 'bg-rose-950/40 border-rose-700/60 text-rose-300')"
          >
            <div>
              <span class="font-bold uppercase">{{ testResult.status }}</span>
              <span v-if="testResult.latency_ms !== null && testResult.latency_ms !== undefined" class="ml-2">({{ Math.round(testResult.latency_ms) }} ms)</span>
              <span v-if="testResult.status_code" class="ml-2 text-gray-300">HTTP {{ testResult.status_code }}</span>
              <span v-if="testResult.error_message" class="ml-2 text-rose-200">: {{ testResult.error_message }}</span>
            </div>
          </div>
        </div>

        <div class="flex items-center justify-between gap-2 px-5 py-3.5 border-t border-gray-800 bg-noc-surface/80 shrink-0 text-xs">
          <button
            type="button"
            @click="runAdhocTest"
            :disabled="testing || !form.target.trim()"
            :title="!form.target.trim() ? 'Enter a target host or URL first' : 'Test connection now'"
            class="px-3 py-1.5 rounded bg-gray-800 hover:bg-cyan-950 text-cyan-300 border border-cyan-700/50 font-bold cursor-pointer disabled:opacity-38 disabled:cursor-not-allowed"
          >
            {{ testing ? 'Testing...' : 'Test Connection' }}
          </button>
          <div class="flex items-center gap-2">
            <button type="button" @click="closeModal" class="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 cursor-pointer">Cancel</button>
            <button type="submit" :disabled="saving" class="px-4 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed">
              {{ saving ? 'Saving...' : (isEdit ? 'Save Changes' : 'Add Endpoint') }}
            </button>
          </div>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useModalEsc } from '../../../utils/useModalEsc'
import { useEndpointForm } from '../../../utils/useEndpointForm'
import NocSelect from '../../common/NocSelect.vue'

const props = defineProps({
  isOpen: { type: Boolean, default: false },
  probe: { type: Object, default: null },
  servers: { type: Array, default: () => [] },
  isScopedOperator: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'saved'])

const {
  typeOptions, form, activeCategory, saving, testing, testResult, isEdit,
  selectType, autoFillName, runAdhocTest, submit, closeModal,
} = useEndpointForm({ props, emit })

const hostOptions = computed(() => [
  ...(!props.isScopedOperator ? [{ value: '', label: '-- Standalone / External --' }] : []),
  ...(props.servers || []).map((s) => ({ value: s.id, label: `${s.hostname} (${s.ip_address})` })),
])

useModalEsc(() => props.isOpen, closeModal)
</script>
