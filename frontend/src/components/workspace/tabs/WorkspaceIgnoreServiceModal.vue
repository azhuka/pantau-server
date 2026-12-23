<script setup>
import { ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'
import { useModalEsc } from '../../../utils/useModalEsc'
import NocSelect from '../../common/NocSelect.vue'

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

useModalEsc(() => Boolean(props.service), () => emit('close'))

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
  <div v-if="service" class="fixed inset-0 z-[30050] bg-black/85 flex items-center justify-center p-4 font-mono select-none">
    <div class="noc-panel rounded-lg max-w-md w-full p-5 space-y-4 shadow-lg border border-amber-500/50">
      <div class="flex items-center justify-between border-b border-gray-800 pb-3">
        <div class="flex items-center gap-2 text-amber-400 font-bold text-xs uppercase tracking-wider">
          <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/>
            <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
            <line x1="2" y1="2" x2="22" y2="22"/>
          </svg>
          <span>Ignore Service Alert</span>
        </div>
        <button type="button" @click="emit('close')" class="text-gray-400 hover:text-white cursor-pointer" title="Close" aria-label="Close">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>

      <div class="bg-noc-void p-2.5 rounded border border-gray-800 text-xs">
        <div class="text-gray-400 text-[10px] uppercase">Target Service</div>
        <div class="font-bold text-cyan-300 mt-0.5">{{ service.service_name }}</div>
        <div class="text-gray-400 text-[11px] mt-0.5">
          Status: <span class="uppercase font-bold text-rose-300">{{ service.status || 'unknown' }}</span>
          <span v-if="service.port"> · Port {{ service.port }}</span>
        </div>
      </div>

      <div class="space-y-1.5 text-xs">
        <label class="text-gray-300 font-bold block">Duration</label>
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
        <label class="text-gray-300 font-bold block">Reason</label>
        <textarea
          v-model="reason"
          rows="2"
          placeholder="Explain why alerts for this service are ignored..."
          class="w-full bg-noc-void border border-gray-700 text-gray-200 rounded p-2 text-xs focus:border-amber-400 focus:outline-none"
        ></textarea>
      </div>

      <div v-if="errorMsg" class="text-[11px] text-rose-300 bg-rose-950/50 border border-rose-800/60 rounded px-2.5 py-1.5">
        {{ errorMsg }}
      </div>

      <div class="flex items-center justify-end gap-2 pt-2 border-t border-gray-800 text-xs">
        <button type="button" @click="emit('close')" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 hover:text-white font-bold cursor-pointer">Cancel</button>
        <button
          type="button"
          :disabled="submitting"
          @click="submit"
          class="px-4 py-1.5 rounded bg-amber-600 hover:bg-amber-500 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed"
          :title="submitting ? 'Saving ignore policy...' : 'Ignore alerts for this service'"
        >
          {{ submitting ? 'Saving...' : 'Ignore' }}
        </button>
      </div>
    </div>
  </div>
</template>
