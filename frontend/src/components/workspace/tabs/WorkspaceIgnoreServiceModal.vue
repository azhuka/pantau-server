<script setup>
import { ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'
import NocSelect from '../../common/NocSelect.vue'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  serverId: { type: [Number, String], required: true },
  service: { type: Object, default: null },
})

const emit = defineEmits(['close', 'done'])

const duration = ref('24h')
const reason = ref('')
const submitting = ref(false)
const errorMsg = ref('')

watch(() => props.service, (svc) => {
  if (svc) {
    duration.value = '24h'
    reason.value = ''
    errorMsg.value = ''
  }
})

async function submit() {
  if (!props.service) return
  if (!reason.value.trim()) {
    errorMsg.value = 'Reason is required to ignore alerts.'
    return
  }
  submitting.value = true
  errorMsg.value = ''
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/services/${props.service.id}/ignore`, {
      method: 'POST',
      body: JSON.stringify({
        duration: duration.value,
        reason: reason.value.trim(),
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (res.ok && data.ok) {
      emit('done', { ok: true, message: data.message || `Alerts ignored for '${props.service.service_name}'.` })
      emit('close')
    } else {
      errorMsg.value = data.detail || data.message || 'Failed to ignore service alerts.'
    }
  } catch (err) {
    errorMsg.value = err.message || 'Network error.'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <NocModal
    :open="Boolean(service)"
    title="Ignore Service Alert"
    variant="warning"
    size="md"
    z-index-class="z-[30050]"
    @close="emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-warn-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/>
        <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
        <line x1="2" y1="2" x2="22" y2="22"/>
      </svg>
    </template>

    <div v-if="service" class="space-y-4">
      <div class="bg-noc-void p-2.5 rounded border border-noc-border text-xs">
        <div class="text-noc-muted text-[10px] uppercase">Target Service</div>
        <div class="font-bold text-noc-accent mt-0.5">{{ service.service_name }}</div>
        <div class="text-noc-muted text-[11px] mt-0.5">
          Status: <span class="uppercase font-bold text-[var(--status-danger-text)]">{{ service.status || 'unknown' }}</span>
          <span v-if="service.port"> · Port {{ service.port }}</span>
        </div>
      </div>

      <div class="space-y-1.5 text-xs">
        <label class="text-noc-sub font-bold block">Duration</label>
        <NocSelect
          v-model="duration"
          full-width
          size="md"
          aria-label="Duration"
          :options="[
            { value: '2h', label: '2 Hours' },
            { value: '24h', label: '24 Hours' },
            { value: '7d', label: '7 Days' },
            { value: '30d', label: '30 Days' },
            { value: 'permanent', label: 'Permanent' },
          ]"
        />
      </div>

      <div class="space-y-1.5 text-xs">
        <label class="text-noc-sub font-bold block">Reason</label>
        <textarea
          v-model="reason"
          rows="2"
          placeholder="Explain why alerts for this service are ignored..."
          class="w-full bg-noc-void border border-noc-border text-noc-text rounded p-2 text-xs focus:border-noc-accent focus:outline-none"
        ></textarea>
      </div>

      <div v-if="errorMsg" class="text-[11px] text-[var(--status-danger-text)] bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] rounded px-2.5 py-1.5">
        {{ errorMsg }}
      </div>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="emit('close')">Cancel</NocButton>
      <NocButton
        variant="warning"
        :loading="submitting"
        :title="submitting ? 'Saving ignore policy...' : 'Ignore alerts for this service'"
        @click="submit"
      >
        {{ submitting ? 'Saving...' : 'Ignore' }}
      </NocButton>
    </template>
  </NocModal>
</template>
