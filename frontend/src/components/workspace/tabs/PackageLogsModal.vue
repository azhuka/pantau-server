<template>
  <NocModal
    :open="Boolean(pkgName)"
    :title="pkgName ? `Package History Logs: ${pkgName}` : ''"
    size="xl"
    z-index-class="z-[100020]"
    minimizable
    :minimized="isMinimized"
    @minimize="minimize"
    @close="$emit('close')"
  >
    <template #icon>
      <span class="w-2 h-2 rounded-full bg-noc-accent shrink-0"></span>
    </template>

    <template #header-extra>
      <NocButton
        size="icon"
        variant="secondary"
        :disabled="loading || !isOnline"
        :disabled-reason="isOnline ? 'Refreshing logs...' : 'Host is offline'"
        title="Refresh package logs"
        aria-label="Refresh package logs"
        @click="fetchLogs"
      >
        <svg class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
      </NocButton>
      <NocButton
        size="icon"
        variant="secondary"
        :disabled="!logText"
        disabled-reason="No logs to copy"
        :title="copied ? 'Copied!' : 'Copy logs to clipboard'"
        :aria-label="copied ? 'Copied!' : 'Copy logs to clipboard'"
        @click="copyLogs"
      >
        <svg v-if="!copied" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
        <svg v-else class="w-3.5 h-3.5 text-[var(--status-ok-text)]" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>
      </NocButton>
    </template>

    <div class="bg-noc-void text-[11px] font-mono leading-relaxed text-noc-sub whitespace-pre-wrap select-text -m-4 p-4 min-h-[260px]">
      <div v-if="loading && !logText" class="text-noc-accent">Loading dpkg/apt logs for {{ pkgName }}...</div>
      <div v-else-if="errorMsg" class="text-[var(--status-danger-text)]">{{ errorMsg }}</div>
      <template v-else>{{ logText }}</template>
    </div>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, watch } from 'vue'
import { useModalMinimize } from '../../../utils/useModalMinimize'
import { copyToClipboard } from '../../../utils/clipboard'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  serverId: { type: Number, default: null },
  pkgName: { type: String, default: '' },
  isOnline: { type: Boolean, default: true },
})
const emit = defineEmits(['close'])

const loading = ref(false)
const logText = ref('')
const errorMsg = ref('')
const copied = ref(false)

async function fetchLogs() {
  if (!props.pkgName || !props.serverId) return
  if (!props.isOnline) {
    errorMsg.value = 'Host is offline.'
    return
  }
  loading.value = true
  errorMsg.value = ''
  logText.value = ''
  try {
    const res = await apiFetch('/api/logs/request', {
      method: 'POST',
      body: JSON.stringify({ server_id: props.serverId, unit: 'PKG_LOGS', detail: props.pkgName, lines: 150 }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)

    for (let i = 0; i < 30; i++) {
      await new Promise(r => setTimeout(r, 500))
      const poll = await apiFetch(`/api/logs/request/${data.id}`)
      const pData = await poll.json().catch(() => ({}))
      if (pData.status === 'success') {
        logText.value = pData.result || `No dpkg/apt log entries found for ${props.pkgName}.`
        return
      }
      if (pData.status === 'failed') {
        throw new Error(pData.result || 'Failed to read package logs')
      }
    }
    throw new Error('Agent request timed out')
  } catch (err) {
    errorMsg.value = err.message || 'Failed to load package logs'
  } finally {
    loading.value = false
  }
}

async function copyLogs() {
  if (!logText.value) return
  if (await copyToClipboard(logText.value)) {
    copied.value = true
    setTimeout(() => { copied.value = false }, 1500)
  }
}

watch(() => props.pkgName, (val) => {
  if (val) fetchLogs()
  else { logText.value = ''; errorMsg.value = '' }
})

const { isMinimized, minimize } = useModalMinimize({
  id: 'package-logs',
  isOpen: () => Boolean(props.pkgName),
  title: () => `Package Logs: ${props.pkgName || 'Package'}`,
  subtitle: () => 'dpkg / apt history',
  onClose: () => emit('close'),
})
</script>
