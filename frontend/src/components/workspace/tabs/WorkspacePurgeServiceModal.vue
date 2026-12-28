<script setup>
import { ref, computed, watch, onUnmounted } from 'vue'
import { apiFetch } from '../../../utils/api'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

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

function handleClose() {
  stopPolling()
  emit('close')
}

onUnmounted(stopPolling)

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
  <NocModal
    :open="Boolean(service)"
    title="Purge Service from Client Server"
    variant="danger"
    size="lg"
    z-index-class="z-[30060]"
    @close="handleClose"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-danger-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <polyline points="3 6 5 6 21 6"/>
        <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>
        <path d="M10 11v6"/><path d="M14 11v6"/>
      </svg>
    </template>

    <div class="space-y-4">
      <div class="text-xs text-[var(--status-danger-text)] bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] rounded p-2.5">
        This destructive action stops, disables, and removes the service package or custom unit directly from the client host.
      </div>

      <div v-if="loadingPreview" class="py-6 text-center text-xs text-noc-accent">
        Inspecting service origin and running dry-run preview...
      </div>

      <template v-else-if="preview">
        <div class="bg-noc-void border border-noc-border rounded p-3 text-xs space-y-1.5">
          <div><span class="text-noc-muted">Unit:</span> <span class="text-noc-accent font-bold">{{ preview.unit }}</span></div>
          <div><span class="text-noc-muted">Type:</span> <span class="text-noc-text font-bold">{{ preview.kind }}</span></div>
          <div v-if="preview.package"><span class="text-noc-muted">Package:</span> <span class="text-[var(--status-warn-text)] font-bold">{{ preview.package }}</span></div>
          <div v-if="preview.unit_path"><span class="text-noc-muted">Unit Path:</span> <span class="text-noc-sub">{{ preview.unit_path }}</span></div>
        </div>

        <div v-if="!preview.supported" class="text-xs text-[var(--status-warn-text)] bg-[var(--status-warn-bg)] border border-[var(--status-warn-border)] rounded p-2.5">
          {{ preview.reason || 'This service cannot be purged automatically.' }}
        </div>

        <template v-else>
          <div class="space-y-1">
            <div class="text-[11px] font-bold text-noc-muted uppercase">Dry-Run Impact Preview</div>
            <pre class="max-h-44 overflow-auto bg-noc-void border border-noc-border rounded p-2.5 text-[11px] text-noc-sub whitespace-pre-wrap">{{ preview.dry_run || 'No preview output returned.' }}</pre>
          </div>

          <div class="space-y-1.5 text-xs">
            <label class="text-noc-sub block">
              Type <span class="font-bold text-[var(--status-danger-text)]">{{ unitName }}</span> to confirm:
            </label>
            <input
              v-model="confirmName"
              type="text"
              :placeholder="unitName"
              class="w-full bg-noc-void border border-noc-border text-noc-text rounded px-2.5 py-1.5 text-xs focus:border-[var(--status-danger-border)] outline-none"
            />
          </div>
        </template>
      </template>

      <div v-if="errorMsg" class="text-[11px] text-[var(--status-danger-text)] bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] rounded px-2.5 py-1.5 whitespace-pre-wrap max-h-32 overflow-auto">
        {{ errorMsg }}
      </div>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="handleClose">Cancel</NocButton>
      <NocButton
        variant="danger"
        :disabled="!canExecute"
        :disabled-reason="!preview?.supported ? 'Purge unavailable for this service' : `Type '${unitName}' to enable`"
        :loading="executing"
        title="Permanently remove this service from client server"
        @click="executePurge"
      >
        {{ executing ? 'Purging...' : 'Purge' }}
      </NocButton>
    </template>
  </NocModal>
</template>
