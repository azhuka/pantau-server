<template>
  <Teleport to="body">
    <div v-if="pkgName" v-show="!isMinimized" class="fixed inset-0 z-[100020] bg-black/75 flex items-center justify-center p-4 font-mono">
      <div class="w-full max-w-4xl max-h-[82vh] flex flex-col rounded-xl bg-noc-surface border border-cyan-500/40 shadow-lg overflow-hidden">
        <div class="flex items-center justify-between px-4 py-3 border-b border-cyan-500/20 bg-noc-void gap-2">
          <div class="flex items-center gap-2 min-w-0">
            <span class="w-2 h-2 rounded-full bg-cyan-400 shrink-0"></span>
            <h3 class="text-xs font-bold text-gray-100 uppercase tracking-wider truncate">
              Package History Logs: <span class="text-cyan-300">{{ pkgName }}</span>
            </h3>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              @click="fetchLogs"
              :disabled="loading || !isOnline"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              :title="isOnline ? 'Refresh package logs' : 'Host is offline'"
             :aria-label="isOnline ? 'Refresh package logs' : 'Host is offline'">
              <svg class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
            </button>
            <button
              type="button"
              @click="copyLogs"
              :disabled="!logText"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              :title="copied ? 'Copied!' : 'Copy logs to clipboard'"
             :aria-label="copied ? 'Copied!' : 'Copy logs to clipboard'">
              <svg v-if="!copied" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
              <svg v-else class="w-3.5 h-3.5 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
            </button>
            <button
              type="button"
              @click="minimize"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer"
              title="Minimize"
              aria-label="Minimize"
            >
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="5" y1="12" x2="19" y2="12"/></svg>
            </button>
            <button
              type="button"
              @click="$emit('close')"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-rose-950 border border-gray-700 text-gray-300 hover:text-rose-300 inline-flex items-center justify-center cursor-pointer"
              title="Close"
             aria-label="Close">
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
        </div>

        <div class="flex-1 overflow-auto p-4 bg-noc-void text-[11px] leading-relaxed text-gray-300 whitespace-pre-wrap select-text">
          <div v-if="loading && !logText" class="text-cyan-400">Loading dpkg/apt logs for {{ pkgName }}...</div>
          <div v-else-if="errorMsg" class="text-rose-400">{{ errorMsg }}</div>
          <template v-else>{{ logText }}</template>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, watch } from 'vue'
import { useModalEsc } from '../../../utils/useModalEsc'
import { useModalMinimize } from '../../../utils/useModalMinimize'
import { copyToClipboard } from '../../../utils/clipboard'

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

useModalEsc(() => Boolean(props.pkgName) && !isMinimized.value, () => emit('close'))
</script>
