<template>
  <div class="space-y-4">
    <!-- Scan Control Bar -->
    <div class="flex items-center justify-between flex-wrap gap-2 p-2.5 rounded-lg bg-noc-void border border-noc-border">
      <div class="flex items-center gap-2 flex-1 min-w-[240px]">
        <input
          v-model="targetPathsInput"
          type="text"
          placeholder="Webroot paths (comma-separated, blank = auto-discover)"
          class="bg-noc-surface border border-noc-border focus:border-cyan-500 rounded px-3 py-1 text-xs text-noc-text outline-none flex-1"
        />
        <button
          v-if="!isViewer"
          type="button"
          :disabled="!isOnline || scanning"
          @click="runWebshellScan"
          class="px-3 py-1 rounded bg-cyan-950 text-cyan-300 border border-cyan-700/60 hover:bg-cyan-900 text-xs font-bold transition inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed whitespace-nowrap"
          :title="!isOnline ? 'Host offline: scan unavailable' : (scanning ? 'Scanning webroots...' : 'Scan PHP files in webroots')"
        >
          <svg class="w-3.5 h-3.5" :class="{ 'animate-spin': scanning }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <span>{{ scanning ? 'Scanning...' : 'Scan Webroots' }}</span>
        </button>
      </div>

      <div class="flex items-center gap-3 text-[11px] text-noc-sub">
        <span v-if="scanReport.scanned_at">
          {{ scanReport.scanned_files || 0 }} files in {{ scanReport.duration_ms || 0 }}ms
          <span v-if="scanReport.truncated" class="text-amber-400">(capped)</span>
        </span>
        <button
          type="button"
          @click="showQuarantine = !showQuarantine"
          class="px-2.5 py-1 rounded border text-[11px] font-semibold transition cursor-pointer"
          :class="showQuarantine ? 'noc-accent-active' : 'bg-noc-surface text-noc-sub border-noc-border hover:text-noc-text'"
        >
          Quarantined ({{ quarantinedFiles.length }})
        </button>
      </div>
    </div>

    <!-- Findings Table -->
    <div v-if="!showQuarantine" class="space-y-2">
      <div class="overflow-x-auto border border-noc-border rounded-lg">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="bg-noc-void border-b border-noc-border text-[10px] uppercase text-noc-muted">
              <th class="py-2 px-3">Risk</th>
              <th class="py-2 px-3">File Path</th>
              <th class="py-2 px-3">Matched Pattern</th>
              <th class="py-2 px-3">Owner</th>
              <th class="py-2 px-3">Modified At</th>
              <th class="py-2 px-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-noc-border/60">
            <tr v-if="pagedFindings.length === 0">
              <td colspan="6" class="py-8 text-center text-noc-muted">
                {{ scanReport.scanned_at ? 'No suspicious webshell or cloaking files detected.' : 'Click Scan Webroots to scan PHP files across discovered webroots.' }}
              </td>
            </tr>
            <tr v-for="f in pagedFindings" :key="f.file_path" class="hover:bg-noc-card-hover/60">
              <td class="py-2 px-3 whitespace-nowrap capitalize">
                <span v-if="isWhitelisted(f.sha256)" class="text-[11px] font-bold text-noc-muted">WHITELISTED</span>
                <span v-else class="inline-flex items-center gap-1.5 font-bold" :class="f.risk === 'high' ? 'text-rose-400' : 'text-amber-400'">
                  <span class="w-2 h-2 rounded-full" :class="f.risk === 'high' ? 'bg-rose-500' : 'bg-amber-400'"></span>
                  {{ f.risk }}
                </span>
              </td>
              <td class="py-2 px-3 text-noc-text break-all">{{ f.file_path }}</td>
              <td class="py-2 px-3 text-noc-sub">{{ f.pattern }} <span class="text-noc-muted">(L{{ f.line_number }})</span></td>
              <td class="py-2 px-3 text-noc-sub whitespace-nowrap">{{ f.owner }}</td>
              <td class="py-2 px-3 text-noc-sub whitespace-nowrap">{{ formatTime(f.modified_at) }}</td>
              <td class="py-2 px-3 text-right whitespace-nowrap relative">
                <button
                  type="button"
                  @click.stop="toggleMenu(f.file_path)"
                  class="px-2 h-[24px] min-w-[58px] rounded border border-noc-border bg-noc-void text-noc-sub hover:text-noc-text text-[11px] font-semibold inline-flex items-center justify-center gap-1 cursor-pointer"
                >
                  <span>Actions</span>
                  <span>▾</span>
                </button>
                <div
                  v-if="openMenuPath === f.file_path"
                  class="absolute right-3 mt-1 w-44 rounded-lg bg-noc-surface border border-noc-border shadow-xl py-1 text-left z-[9999]"
                >
                  <button type="button" :disabled="!isOnline" @click="previewFile(f)" class="w-full px-3 py-1.5 text-[11px] text-noc-text hover:bg-noc-card-hover text-left cursor-pointer disabled:opacity-40">Preview Code</button>
                  <button v-if="!isViewer" type="button" :disabled="!isOnline" @click="openMenuPath = null; $emit('open-file-manager', parentDir(f.file_path))" class="w-full px-3 py-1.5 text-[11px] text-noc-text hover:bg-noc-card-hover text-left cursor-pointer disabled:opacity-40">Open in File Manager</button>
                  <button v-if="!isViewer" type="button" :disabled="!isOnline || busyAction" @click="quarantineFile(f)" class="w-full px-3 py-1.5 text-[11px] text-rose-400 hover:bg-noc-card-hover text-left cursor-pointer disabled:opacity-40">Quarantine</button>
                  <button v-if="!isViewer" type="button" @click="toggleWhitelist(f.sha256, !isWhitelisted(f.sha256))" class="w-full px-3 py-1.5 text-[11px] text-amber-300 hover:bg-noc-card-hover text-left cursor-pointer">
                    {{ isWhitelisted(f.sha256) ? 'Remove Whitelist' : 'Whitelist Hash' }}
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <NocTablePagination
        :total="findings.length"
        :page="currentPage"
        :page-size="pageSize"
        unit-label="findings"
        @update:page="currentPage = $event"
        @update:page-size="pageSize = $event; currentPage = 1"
      />
    </div>

    <!-- Quarantined Files View -->
    <div v-else class="overflow-x-auto border border-noc-border rounded-lg">
      <table class="w-full text-left border-collapse text-xs">
        <thead>
          <tr class="bg-noc-void border-b border-noc-border text-[10px] uppercase text-noc-muted">
            <th class="py-2 px-3">Original Path</th>
            <th class="py-2 px-3">Pattern</th>
            <th class="py-2 px-3">SHA-256</th>
            <th class="py-2 px-3">Quarantined At</th>
            <th class="py-2 px-3 text-right">Actions</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-noc-border/60">
          <tr v-if="quarantinedFiles.length === 0">
            <td colspan="5" class="py-6 text-center text-noc-muted">No files in quarantine.</td>
          </tr>
          <tr v-for="q in quarantinedFiles" :key="q.id" class="hover:bg-noc-card-hover/60">
            <td class="py-2 px-3 text-noc-text break-all">{{ q.original_path }}</td>
            <td class="py-2 px-3 text-noc-sub">{{ q.pattern }}</td>
            <td class="py-2 px-3 text-noc-muted">{{ (q.sha256 || '').slice(0, 12) }}...</td>
            <td class="py-2 px-3 text-noc-sub whitespace-nowrap">{{ formatTime(q.quarantined_at) }}</td>
            <td class="py-2 px-3 text-right whitespace-nowrap">
              <div v-if="!isViewer" class="inline-flex items-center gap-1">
                <button type="button" :disabled="!isOnline || busyAction" @click="restoreQuarantined(q.id)" class="w-[26px] h-[26px] rounded border border-noc-border bg-noc-void text-emerald-400 hover:border-emerald-600/60 inline-flex items-center justify-center cursor-pointer disabled:opacity-40" title="Restore file to original path" aria-label="Restore file">
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 14 4 9 9 4"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/></svg>
                </button>
                <button type="button" :disabled="!isOnline || busyAction" @click="deleteQuarantined(q.id)" class="w-[26px] h-[26px] rounded border border-noc-border bg-noc-void text-rose-400 hover:border-rose-600/60 inline-flex items-center justify-center cursor-pointer disabled:opacity-40" title="Delete permanently" aria-label="Delete permanently">
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Read-Only Code Preview Modal -->
    <div v-if="previewModal" class="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4">
      <div class="bg-noc-surface border border-noc-border rounded-xl max-w-3xl w-full p-4 space-y-3 shadow-xl">
        <div class="flex items-center justify-between border-b border-noc-border pb-2">
          <div class="truncate pr-4">
            <h4 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">Code Preview (Read-Only)</h4>
            <p class="text-[11px] text-noc-muted truncate">{{ previewModal.path }} · {{ previewModal.pattern }}</p>
          </div>
          <button type="button" @click="previewModal = null" class="w-[26px] h-[26px] rounded border border-noc-border bg-noc-void text-noc-sub hover:text-noc-text inline-flex items-center justify-center cursor-pointer" title="Close" aria-label="Close">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <pre class="p-3 rounded bg-noc-void border border-noc-border text-[11px] text-noc-text max-h-[60vh] overflow-auto whitespace-pre">{{ previewModal.content }}</pre>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { apiFetch } from '../../../utils/api'
import { useToast } from '../../../utils/useToast'
import NocTablePagination from '../../common/NocTablePagination.vue'

const props = defineProps({
  serverId: { type: Number, required: true },
  webshellScan: { type: Object, default: () => ({ findings: [] }) },
  quarantinedFiles: { type: Array, default: () => [] },
  ignoredHashes: { type: Array, default: () => [] },
  isOnline: { type: Boolean, default: false },
  isViewer: { type: Boolean, default: false },
})

const emit = defineEmits(['refresh', 'open-file-manager'])
const toast = useToast()
const targetPathsInput = ref('')
const scanning = ref(false)
const busyAction = ref(false)
const showQuarantine = ref(false)
const openMenuPath = ref(null)
const currentPage = ref(1)
const pageSize = ref(10)
const previewModal = ref(null)
const localScanResult = ref(null)

const scanReport = computed(() => localScanResult.value || props.webshellScan || {})
const findings = computed(() => Array.isArray(scanReport.value?.findings) ? scanReport.value.findings : [])
const pagedFindings = computed(() => {
  if (pageSize.value === 'all') return findings.value
  const lim = Number(pageSize.value) || 10
  const start = (currentPage.value - 1) * lim
  return findings.value.slice(start, start + lim)
})
const ignoredSet = computed(() => new Set(props.ignoredHashes || []))
const isWhitelisted = (sha) => ignoredSet.value.has(sha)

function toggleMenu(path) {
  openMenuPath.value = openMenuPath.value === path ? null : path
}

async function dispatchAndWait(action, params) {
  const res = await apiFetch(`/api/servers/${props.serverId}/actions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, params }),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok || !data.command_id) {
    throw new Error(data.detail || `Failed to dispatch ${action}`)
  }
  for (let i = 0; i < 30; i++) {
    await new Promise(r => setTimeout(r, 700))
    const poll = await apiFetch(`/api/servers/${props.serverId}/commands/${data.command_id}`)
    const st = await poll.json().catch(() => ({}))
    if (st.status === 'success') return st.result
    if (st.status === 'failed') throw new Error(st.result || `${action} failed`)
  }
  throw new Error('Command timed out')
}

async function runWebshellScan() {
  if (!props.isOnline || scanning.value) return
  scanning.value = true
  try {
    const raw = await dispatchAndWait('web_security_scan', { path: targetPathsInput.value.trim() })
    localScanResult.value = JSON.parse(raw)
    toast.success(`Webshell scan finished: ${localScanResult.value.findings?.length || 0} finding(s).`)
    emit('refresh')
  } catch (e) {
    toast.error(e.message || 'Webshell scan failed')
  } finally {
    scanning.value = false
  }
}

async function previewFile(f) {
  openMenuPath.value = null
  try {
    const content = await dispatchAndWait('web_file_preview', { path: f.file_path })
    previewModal.value = { path: f.file_path, pattern: f.pattern, content }
  } catch (e) {
    toast.error(e.message || 'Preview failed')
  }
}

async function quarantineFile(f) {
  openMenuPath.value = null
  busyAction.value = true
  try {
    await dispatchAndWait('web_file_quarantine', { path: f.file_path, pattern: f.pattern })
    if (localScanResult.value?.findings) {
      localScanResult.value.findings = localScanResult.value.findings.filter(x => x.file_path !== f.file_path)
    }
    toast.success('File moved to agent quarantine.')
    setTimeout(() => emit('refresh'), 1200)
  } catch (e) {
    toast.error(e.message || 'Quarantine failed')
  } finally {
    busyAction.value = false
  }
}

async function restoreQuarantined(id) {
  busyAction.value = true
  try {
    const msg = await dispatchAndWait('web_file_restore', { id })
    toast.success(msg || 'File restored.')
    setTimeout(() => emit('refresh'), 1200)
  } catch (e) {
    toast.error(e.message || 'Restore failed')
  } finally {
    busyAction.value = false
  }
}

async function deleteQuarantined(id) {
  busyAction.value = true
  try {
    await dispatchAndWait('web_file_delete', { id })
    toast.success('Quarantined file deleted.')
    setTimeout(() => emit('refresh'), 1200)
  } catch (e) {
    toast.error(e.message || 'Delete failed')
  } finally {
    busyAction.value = false
  }
}

async function toggleWhitelist(sha256, ignore) {
  openMenuPath.value = null
  const res = await apiFetch(`/api/servers/${props.serverId}/security-scan/webshell-ignore`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sha256, ignore }),
  })
  if (res.ok) emit('refresh')
  else toast.error('Failed to update webshell whitelist')
}

function formatTime(iso) {
  if (!iso) return '-'
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString()
}

function parentDir(p) {
  const idx = String(p || '').lastIndexOf('/')
  return idx > 0 ? p.slice(0, idx) : '/'
}

function onDocClick() { openMenuPath.value = null }
function onKeyDown(e) { if (e.key === 'Escape' && previewModal.value) previewModal.value = null }

onMounted(() => {
  document.addEventListener('click', onDocClick)
  window.addEventListener('keydown', onKeyDown)
})
onUnmounted(() => {
  document.removeEventListener('click', onDocClick)
  window.removeEventListener('keydown', onKeyDown)
})
</script>
