<script setup>
import { ref, computed, watch, onUnmounted } from 'vue'
import { apiFetch } from '../../../utils/api'
import { useModalEsc } from '../../../utils/useModalEsc'

const props = defineProps({
  serverId: { type: [Number, String], required: true },
  service: { type: Object, default: null },
})

const emit = defineEmits(['close', 'done'])

const loadingPreview = ref(false)
const executing = ref(false)
const preview = ref(null)
const errorMsg = ref('')
const confirmName = ref('')
let pollTimer = null

const unitName = computed(() => {
  const raw = props.service?.process_name || props.service?.service_name || ''
  return String(raw).trim().replace(/\.service$/i, '')
})

const canExecute = computed(() => (
  Boolean(preview.value?.supported)
  && !loadingPreview.value
  && !executing.value
  && confirmName.value.trim() === unitName.value
))

function stopPolling() {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
}

onUnmounted(stopPolling)
useModalEsc(() => Boolean(props.service), () => { stopPolling(); emit('close') })

async function pollCommand(cmdId, attempts = 45) {
  for (let i = 0; i < attempts; i++) {
    await new Promise(r => { pollTimer = setTimeout(r, 1500) })
    const res = await apiFetch(`/api/servers/${props.serverId}/commands/${cmdId}`)
    if (!res.ok) continue
    const data = await res.json().catch(() => ({}))
    if (data.status === 'success' || data.status === 'failed') {
      return data
    }
  }
  return { status: 'failed', result: 'Timed out waiting for agent response.' }
}

async function loadPreview() {
  stopPolling()
  preview.value = null
  errorMsg.value = ''
  confirmName.value = ''
  if (!props.service || !unitName.value) return
  loadingPreview.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/actions`, {
      method: 'POST',
      body: JSON.stringify({
        action: 'purge_service_preview',
        params: { unit: unitName.value, service_name: props.service.service_name },
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok || !data.ok || !data.command_id) {
      errorMsg.value = data.detail || data.message || 'Failed to request purge preview.'
      return
    }
    const result = await pollCommand(data.command_id, 30)
    if (result.status !== 'success') {
      errorMsg.value = result.result || 'Preview failed on client host.'
      return
    }
    preview.value = JSON.parse(result.result || '{}')
  } catch (err) {
    errorMsg.value = err.message || 'Failed to load purge preview.'
  } finally {
    loadingPreview.value = false
  }
}

watch(() => props.service, (svc) => {
  if (svc) loadPreview()
  else stopPolling()
})

async function executePurge() {
  if (!canExecute.value) return
  executing.value = true
  errorMsg.value = ''
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/actions`, {
      method: 'POST',
      body: JSON.stringify({
        action: 'purge_service',
        params: {
          unit: unitName.value,
          service_name: props.service.service_name,
          confirm_name: confirmName.value.trim(),
        },
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok || !data.ok || !data.command_id) {
      errorMsg.value = data.detail || data.message || 'Failed to queue purge command.'
      return
    }
    const result = await pollCommand(data.command_id, 90)
    if (result.status === 'success') {
      emit('done', { ok: true, message: `Service '${unitName.value}' purged from server.` })
      emit('close')
    } else {
      errorMsg.value = result.result || 'Purge failed on client host.'
    }
  } catch (err) {
    errorMsg.value = err.message || 'Network error while purging service.'
  } finally {
    executing.value = false
  }
}
</script>

<template>
  <div v-if="service" class="fixed inset-0 z-[30060] bg-black/85 flex items-center justify-center p-4 font-mono select-none">
    <div class="noc-panel rounded-lg max-w-lg w-full p-5 space-y-4 shadow-lg border border-rose-600/60">
      <div class="flex items-center justify-between border-b border-gray-800 pb-3">
        <div class="flex items-center gap-2 text-rose-400 font-bold text-xs uppercase tracking-wider">
          <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="3 6 5 6 21 6"/>
            <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>
            <path d="M10 11v6"/><path d="M14 11v6"/>
          </svg>
          <span>Purge Service from Client Server</span>
        </div>
        <button type="button" @click="stopPolling(); emit('close')" class="text-gray-400 hover:text-white cursor-pointer" title="Close" aria-label="Close">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>

      <div class="text-xs text-rose-200 bg-rose-950/40 border border-rose-800/60 rounded p-2.5">
        This destructive action stops, disables, and removes the service package or custom unit directly from the client host.
      </div>

      <div v-if="loadingPreview" class="py-6 text-center text-xs text-cyan-300">
        Inspecting service origin and running dry-run preview...
      </div>

      <template v-else-if="preview">
        <div class="bg-noc-void border border-gray-800 rounded p-3 text-xs space-y-1.5">
          <div><span class="text-gray-400">Unit:</span> <span class="text-cyan-300 font-bold">{{ preview.unit }}</span></div>
          <div><span class="text-gray-400">Type:</span> <span class="text-gray-200 font-bold">{{ preview.kind }}</span></div>
          <div v-if="preview.package"><span class="text-gray-400">Package:</span> <span class="text-amber-300 font-bold">{{ preview.package }}</span></div>
          <div v-if="preview.unit_path"><span class="text-gray-400">Unit Path:</span> <span class="text-gray-300">{{ preview.unit_path }}</span></div>
        </div>

        <div v-if="!preview.supported" class="text-xs text-amber-200 bg-amber-950/40 border border-amber-700/60 rounded p-2.5">
          {{ preview.reason || 'This service cannot be purged automatically.' }}
        </div>

        <template v-else>
          <div class="space-y-1">
            <div class="text-[11px] font-bold text-gray-400 uppercase">Dry-Run Impact Preview</div>
            <pre class="max-h-44 overflow-auto bg-black/70 border border-gray-800 rounded p-2.5 text-[11px] text-gray-200 whitespace-pre-wrap">{{ preview.dry_run || 'No preview output returned.' }}</pre>
          </div>

          <div class="space-y-1.5 text-xs">
            <label class="text-gray-300 block">
              Type <span class="font-bold text-rose-300">{{ unitName }}</span> to confirm:
            </label>
            <input
              v-model="confirmName"
              type="text"
              :placeholder="unitName"
              class="w-full bg-noc-void border border-gray-700 text-gray-100 rounded px-2.5 py-1.5 text-xs focus:border-rose-500 outline-none"
            />
          </div>
        </template>
      </template>

      <div v-if="errorMsg" class="text-[11px] text-rose-300 bg-rose-950/50 border border-rose-800/60 rounded px-2.5 py-1.5 whitespace-pre-wrap max-h-32 overflow-auto">
        {{ errorMsg }}
      </div>

      <div class="flex items-center justify-end gap-2 pt-2 border-t border-gray-800 text-xs">
        <button type="button" @click="stopPolling(); emit('close')" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 hover:text-white font-bold cursor-pointer">Cancel</button>
        <button
          type="button"
          :disabled="!canExecute"
          @click="executePurge"
          class="px-4 py-1.5 rounded bg-rose-700 hover:bg-rose-600 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed"
          :title="!preview?.supported ? 'Purge unavailable for this service' : (confirmName.trim() !== unitName ? `Type '${unitName}' to enable` : 'Permanently remove this service from client server')"
        >
          {{ executing ? 'Purging...' : 'Purge' }}
        </button>
      </div>
    </div>
  </div>
</template>
