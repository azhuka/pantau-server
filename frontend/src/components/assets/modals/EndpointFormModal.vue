<template>
  <NocModal
    :open="isOpen"
    :title="isEdit ? 'Edit Endpoint' : 'Add Endpoint'"
    size="xl"
    z-index-class="z-[100000]"
    @close="closeModal"
  >
    <form id="endpoint-form" @submit.prevent="submit" class="space-y-4 text-xs">
      <div>
        <label class="block text-noc-muted font-bold mb-1.5 uppercase">Probe Type</label>
        <div class="grid grid-cols-3 gap-2">
          <button
            v-for="opt in typeOptions"
            :key="opt.key"
            type="button"
            @click="selectType(opt.key)"
            class="px-3 py-2 rounded border text-left transition cursor-pointer flex items-center gap-2"
            :class="activeCategory === opt.key ? 'bg-noc-accent/15 border-noc-accent text-noc-accent font-bold' : 'bg-noc-surface border-noc-border text-noc-muted hover:border-noc-border-strong hover:text-noc-text'"
          >
            <span class="w-2 h-2 rounded-full shrink-0" :class="activeCategory === opt.key ? 'bg-noc-accent' : 'bg-noc-muted'"></span>
            <span>{{ opt.label }}</span>
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="block text-noc-muted font-bold mb-1">Endpoint Name *</label>
          <input v-model="form.name" required maxlength="100" placeholder="e.g. Main Portal API, Core Router" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text focus:border-noc-accent focus:outline-none" />
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1">Environment &amp; Criticality</label>
          <NocSelect
            v-model="form.environment"
            full-width
            size="md"
            aria-label="Environment & Criticality"
            :options="[
              { value: 'production_core', label: 'Production Core' },
              { value: 'production_standard', label: 'Production Standard' },
              { value: 'non_production', label: 'Non-Production' },
            ]"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="block text-noc-muted font-bold mb-1">
            {{ activeCategory === 'web' ? 'Target URL *' : 'Target Host / IP *' }}
          </label>
          <input
            v-model="form.target"
            @blur="autoFillName"
            required
            :placeholder="activeCategory === 'web' ? 'https://example.com or http://172.30.1.10:8080' : 'e.g. 172.30.1.1 or db.internal'"
            class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text focus:border-noc-accent focus:outline-none"
          />
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1">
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

      <div v-if="activeCategory === 'tcp'" class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="block text-noc-muted font-bold mb-1">TCP Port *</label>
          <input v-model.number="form.port" type="number" min="1" max="65535" required placeholder="e.g. 3306, 5432, 443" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text focus:border-noc-accent focus:outline-none" />
        </div>
      </div>

      <details class="border border-noc-border rounded-lg p-3 bg-noc-surface/60">
        <summary class="cursor-pointer text-noc-accent font-bold select-none">Advanced Settings (Optional)</summary>
        <div class="mt-3 space-y-3">
          <div v-if="activeCategory === 'web'" class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="block text-noc-muted font-bold mb-1">HTTP Method</label>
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
              <label class="block text-noc-muted font-bold mb-1">Expected Status</label>
              <input v-model="form.expected_status" placeholder="200-299" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text" />
            </div>
            <div>
              <label class="block text-noc-muted font-bold mb-1">Keyword Match (Optional)</label>
              <input v-model="form.keyword_match" placeholder="Required text in response body" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text" />
            </div>
            <div class="flex items-end pb-1.5">
              <label class="flex items-center gap-2 text-noc-sub cursor-pointer">
                <input type="checkbox" v-model="form.ssl_verify" class="accent-cyan-500" />
                <span>Verify TLS / SSL Certificate</span>
              </label>
            </div>
          </div>

          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <label class="block text-noc-muted font-bold mb-1">Interval (sec)</label>
              <input v-model.number="form.interval_seconds" type="number" min="10" max="3600" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text" />
            </div>
            <div>
              <label class="block text-noc-muted font-bold mb-1">Timeout (sec)</label>
              <input v-model.number="form.timeout_seconds" type="number" min="1" max="30" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text" />
            </div>
            <div>
              <label class="block text-noc-muted font-bold mb-1">Latency Warn (ms)</label>
              <input v-model.number="form.latency_threshold_ms" type="number" min="50" max="30000" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text" />
            </div>
            <div>
              <label class="block text-noc-muted font-bold mb-1">Fail Threshold</label>
              <input v-model.number="form.consecutive_threshold" type="number" min="1" max="10" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text" />
            </div>
          </div>
        </div>
      </details>

      <div
        v-if="testResult"
        class="p-2.5 rounded border text-xs flex items-center justify-between gap-2"
        :class="testResult.status === 'up' ? 'bg-[var(--status-ok-bg)] border-[var(--status-ok-border)] text-[var(--status-ok-text)]' : (testResult.status === 'degraded' ? 'bg-[var(--status-warn-bg)] border-[var(--status-warn-border)] text-[var(--status-warn-text)]' : 'bg-[var(--status-danger-bg)] border-[var(--status-danger-border)] text-[var(--status-danger-text)]')"
      >
        <div>
          <span class="font-bold uppercase">{{ testResult.status }}</span>
          <span v-if="testResult.latency_ms !== null && testResult.latency_ms !== undefined" class="ml-2">({{ Math.round(testResult.latency_ms) }} ms)</span>
          <span v-if="testResult.status_code" class="ml-2 text-noc-sub">HTTP {{ testResult.status_code }}</span>
          <span v-if="testResult.error_message" class="ml-2">: {{ testResult.error_message }}</span>
        </div>
      </div>
    </form>

    <template #footer>
      <div class="w-full flex items-center justify-between gap-2">
        <NocButton
          variant="secondary"
          :disabled="!form.target.trim()"
          disabled-reason="Enter a target host or URL first"
          :loading="testing"
          title="Test connection now"
          @click="runAdhocTest"
        >
          {{ testing ? 'Testing...' : 'Test Connection' }}
        </NocButton>
        <div class="flex items-center gap-2">
          <NocButton variant="secondary" @click="closeModal">Cancel</NocButton>
          <NocButton type="submit" form="endpoint-form" variant="primary" :loading="saving">
            {{ saving ? 'Saving...' : (isEdit ? 'Save Changes' : 'Add Endpoint') }}
          </NocButton>
        </div>
      </div>
    </template>
  </NocModal>
</template>

<script setup>
import { computed } from 'vue'
import { useEndpointForm } from '../../../utils/useEndpointForm'
import NocSelect from '../../common/NocSelect.vue'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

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
</script>
