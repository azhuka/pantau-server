<template>
  <div class="noc-panel rounded-xl p-4 font-mono space-y-3">

    <div class="flex items-center justify-between border-b border-cyan-500/20 pb-2 flex-wrap gap-2">
      <div class="flex items-center gap-2">
        <h3 class="text-xs font-bold text-cyan-300 uppercase tracking-wider">System Logs</h3>
        <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-noc-void border border-gray-800 text-cyan-300">{{ selectedSource }}</span>
        <span v-if="pollStatus" class="text-[11px] text-amber-300">{{ pollStatus }}</span>
      </div>
      <div class="flex items-center gap-1.5">
        <button
          type="button"
          @click="analyzeVisibleLogs"
          :disabled="isViewer || filteredLines.length === 0"
          :style="(isViewer || filteredLines.length === 0) ? 'opacity: 0.38; cursor: not-allowed;' : ''"
          :title="isViewer ? 'Viewer accounts cannot trigger log analysis' : (filteredLines.length === 0 ? 'Load log lines first before running analysis' : 'Analyze currently visible log lines for errors, anomalies, and root causes')"
          class="px-2 h-[26px] flex items-center gap-1 rounded bg-cyan-900/50 hover:bg-cyan-800/70 border border-cyan-500/40 text-cyan-200 text-[10px] font-bold transition"
          :class="(isViewer || filteredLines.length === 0) ? '' : 'cursor-pointer'"
        >
          <svg class="w-3 h-3 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
          </svg>
          <span>Analysis</span>
        </button>
        <button type="button" @click="fetchOnDemandLogs" :disabled="!serverOnline" class="w-[26px] h-[26px] p-0 flex items-center justify-center rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 transition cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="serverOnline ? 'Refresh log output from agent' : 'Host is offline'" :aria-label="serverOnline ? 'Refresh log output from agent' : 'Host is offline'">
          <svg class="w-3.5 h-3.5" :class="{ 'animate-spin': fetching }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
        </button>
        <button type="button" @click="downloadLogs" :disabled="filteredLines.length === 0" class="w-[26px] h-[26px] p-0 flex items-center justify-center rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 transition cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="filteredLines.length === 0 ? 'No log lines to download' : 'Download visible log lines (.log)'" :aria-label="filteredLines.length === 0 ? 'No log lines to download' : 'Download visible log lines (.log)'">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
        </button>
      </div>
    </div>

    <NocFilterPanel
      :has-active-filters="Boolean(levelFilter !== 'all' || search.trim())"
      :summary-text="`${filteredLines.length} / ${rawLines.length} lines`"
      compact
      @reset="levelFilter = 'all'; search = ''"
    >
      <template #fields>
        <div class="noc-filter-col" style="min-width:210px;max-width:300px">
          <label class="noc-filter-label">{{ t('flt_log_source') }}</label>
          <NocSelect
            :model-value="selectedSource"
            @update:model-value="(val) => { selectedSource = val; fetchOnDemandLogs() }"
            full-width
            :aria-label="t('flt_log_source')"
            :options="logSourceOptions"
          />
        </div>

        <div class="noc-filter-col">
          <label class="noc-filter-label">{{ t('flt_log_lines') }}</label>
          <NocSelect
            :model-value="lineLimit"
            @update:model-value="(val) => { lineLimit = Number(val); fetchOnDemandLogs() }"
            :aria-label="t('flt_log_lines')"
            :options="[
              { value: 50, label: '50 Lines' },
              { value: 100, label: '100 Lines' },
              { value: 200, label: '200 Lines' },
              { value: 500, label: '500 Lines' },
              { value: 1000, label: '1000 Lines' },
            ]"
          />
        </div>

        <div class="noc-filter-col">
          <label class="noc-filter-label">{{ t('flt_log_level') }}</label>
          <NocSelect
            v-model="levelFilter"
            :aria-label="t('flt_log_level')"
            :options="[
              { value: 'all', label: 'All Levels' },
              { value: 'err', label: 'Error / Critical' },
              { value: 'warn', label: 'Warning' },
              { value: 'http_err', label: 'HTTP 4xx / 5xx' },
              { value: 'info', label: 'Info / Notice' },
            ]"
          />
        </div>

        <div class="noc-filter-col-search">
          <label class="noc-filter-label" for="log-keyword-input">{{ t('flt_log_search') }}</label>
          <div class="noc-filter-search-box">
            <svg class="w-3.5 h-3.5 text-gray-500 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input id="log-keyword-input" v-model="search" type="search" placeholder="Filter lines by keyword..." />
          </div>
        </div>
      </template>
    </NocFilterPanel>

    <!-- Precision Row-by-Row Log Viewport (Zero-Fake Data) -->
    <div class="bg-noc-void border border-cyan-900/60 rounded-lg max-h-[430px] overflow-y-auto">
      <div v-if="filteredLines.length === 0" class="py-10 px-4 text-center text-xs text-gray-400">
        {{ fetching ? 'Loading logs...' : (rawLines.length === 0 ? (pollStatus || (hasFetched ? 'Log source is empty (0 lines).' : 'Select a log source or click Refresh.')) : 'No log lines match the active level/keyword filter.') }}
      </div>
      <div v-for="entry in filteredLines" :key="entry.num" class="noc-log-row">
        <div class="noc-log-num">{{ entry.num }}</div>
        <div class="noc-log-line" :class="lineColorClass(entry.text)">{{ entry.text }}</div>
      </div>
    </div>
    <AiAdvisoryModal
      :is-open="aiOpen"
      :title="`AI Log Analysis: ${selectedSource}`"
      :loading="aiLoading"
      :error-msg="aiError"
      :analysis="aiAnalysis"
      :meta-label="aiMeta"
      :allow-refresh="false"
      @close="closeAiModal"
    />
  </div>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../../../i18n'
import NocFilterPanel from '../../common/NocFilterPanel.vue'
import NocSelect from '../../common/NocSelect.vue'
import AiAdvisoryModal from '../../common/AiAdvisoryModal.vue'
import { useAiAdvisoryModal } from '../../../utils/useAiAdvisoryModal'

const { t } = useI18n()

const props = defineProps({
  serverId: { type: Number, default: null },
  serverOnline: { type: Boolean, default: false },
  isViewer: { type: Boolean, default: false },
  logsList: { type: Array, default: () => [] },
  availableLogs: { type: Array, default: () => [] },
  initialSource: { type: String, default: '' },
})

const selectedSource = ref(props.initialSource || 'SYSTEM_ERRORS')
const lineLimit = ref(200)
const levelFilter = ref('all')
const search = ref('')
const rawLogText = ref('')
const hasFetched = ref(false)
const fetching = ref(false)
const pollStatus = ref('')
let pollCancelled = false
let fetchSeq = 0

const groupedSources = computed(() => {
  const groups = {}
  const list = props.availableLogs?.length
    ? props.availableLogs
    : [{ id: 'SYSTEM_ERRORS', group: 'System & Security', name: 'System Critical Errors', desc: 'journalctl -p 0..3' }, { id: 'AUTH', group: 'System & Security', name: 'Auth Log', desc: '/var/log/auth.log' }, { id: 'SYSLOG', group: 'System & Security', name: 'Syslog', desc: '/var/log/syslog' }]
  for (const s of list) {
    const g = s.group || 'System'
    if (!groups[g]) groups[g] = []
    groups[g].push(s)
  }
  return groups
})

const logSourceOptions = computed(() => {
  const out = []
  for (const [grp, items] of Object.entries(groupedSources.value)) {
    for (const src of items) {
      out.push({ value: src.id, label: `[${grp}] ${src.name} (${src.desc || src.id})` })
    }
  }
  return out
})

watch(() => props.serverId, (newId, oldId) => {
  if (newId === oldId) return
  fetchSeq++
  rawLogText.value = ''
  hasFetched.value = false
  pollStatus.value = ''
  fetching.value = false
  search.value = ''
  levelFilter.value = 'all'
  selectedSource.value = props.initialSource || 'SYSTEM_ERRORS'
  if (newId && props.serverOnline) fetchOnDemandLogs()
})

watch(() => props.initialSource, (src) => {
  if (src) {
    selectedSource.value = src
    fetchOnDemandLogs()
  }
})

watch(() => props.availableLogs, (list) => {
  if (props.initialSource) return
  if (Array.isArray(list) && list.length && !list.some(s => s.id === selectedSource.value)) {
    selectedSource.value = list[0].id
  }
}, { immediate: true })

const rawLines = computed(() => {
  if (rawLogText.value) {
    return rawLogText.value.split('\n').filter((l, i, arr) => !(i === arr.length - 1 && l === ''))
  }
  if (!hasFetched.value && !fetching.value && selectedSource.value === 'SYSTEM_ERRORS') {
    return (props.logsList || []).map(item => typeof item === 'string' ? item : `[${item.time || '-'}] ${item.unit || ''} ${item.msg || item.message || JSON.stringify(item)}`)
  }
  return []
})

const RE_ERR = /\b(err|error|crit|critical|emerg|emergency|fatal|panic|fail|failed)\b/i
const RE_WARN = /\b(warn|warning)\b/i
const RE_HTTP_5XX = /(?:HTTP\/\d(?:\.\d)?"\s+|status[=:]\s*|"\s+)(5\d\d)\b/i
const RE_HTTP_4XX = /(?:HTTP\/\d(?:\.\d)?"\s+|status[=:]\s*|"\s+)(4\d\d)\b/i
const RE_HTTP_ERR = /(?:HTTP\/\d(?:\.\d)?"\s+|status[=:]\s*|"\s+)(4\d\d|5\d\d)\b/i
const RE_INFO = /\b(info|notice)\b|(?:HTTP\/\d(?:\.\d)?"\s+|status[=:]\s*|"\s+)(200|201|204|301|302|304)\b/i

const filteredLines = computed(() => {
  const q = search.value.toLowerCase().trim()
  const lvl = levelFilter.value
  const out = []
  rawLines.value.forEach((line, idx) => {
    if (lvl === 'err' && !(RE_ERR.test(line) || RE_HTTP_5XX.test(line))) return
    if (lvl === 'warn' && !(RE_WARN.test(line) || RE_HTTP_4XX.test(line))) return
    if (lvl === 'http_err' && !RE_HTTP_ERR.test(line)) return
    if (lvl === 'info' && !RE_INFO.test(line)) return
    if (q && !line.toLowerCase().includes(q)) return
    out.push({ num: idx + 1, text: line })
  })
  return out
})

function lineColorClass(line) {
  if (RE_ERR.test(line) || RE_HTTP_5XX.test(line)) return 'text-rose-300'
  if (RE_WARN.test(line) || RE_HTTP_4XX.test(line)) return 'text-amber-300'
  return 'text-gray-300'
}

async function fetchOnDemandLogs() {
  if (!props.serverId || !props.serverOnline) return
  const seq = ++fetchSeq
  fetching.value = true
  hasFetched.value = true
  rawLogText.value = ''
  pollStatus.value = 'Dispatching log request...'
  pollCancelled = false
  try {
    const res = await apiFetch('/api/logs/request', {
      method: 'POST',
      body: JSON.stringify({ server_id: props.serverId, unit: selectedSource.value, lines: lineLimit.value })
    })
    if (seq !== fetchSeq || pollCancelled) return
    const data = await res.json().catch(() => ({}))
    if (!res.ok || !data.id) { pollStatus.value = data.detail || 'Request failed'; return }
    const deadline = Date.now() + 25000
    let completed = false
    while (!pollCancelled && seq === fetchSeq && Date.now() < deadline) {
      await new Promise(r => setTimeout(r, 1200))
      if (pollCancelled || seq !== fetchSeq) return
      const pRes = await apiFetch(`/api/logs/request/${data.id}`)
      if (pollCancelled || seq !== fetchSeq) return
      const pData = await pRes.json().catch(() => ({}))
      if (pData.status === 'success') { rawLogText.value = pData.result || ''; pollStatus.value = ''; completed = true; break }
      if (pData.status === 'failed') { pollStatus.value = pData.result || 'Agent failed to read log'; completed = true; break }
      pollStatus.value = pData.status === 'executing' ? 'Reading log file...' : 'Queued for agent...'
    }
    if (!completed && !pollCancelled && seq === fetchSeq) {
      pollStatus.value = 'Log request timed out (agent did not respond within 25s)'
    }
  } catch (e) {
    if (seq === fetchSeq && !pollCancelled) pollStatus.value = 'Network error'
  } finally {
    if (seq === fetchSeq) fetching.value = false
  }
}

function downloadLogs() {
  const blob = new Blob([filteredLines.value.map(x => x.text).join('\n')], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = `server-${props.serverId || 'host'}-${selectedSource.value}.log`; a.click()
  URL.revokeObjectURL(url)
}

onMounted(() => { if (props.serverId && props.serverOnline) fetchOnDemandLogs() })
onUnmounted(() => { pollCancelled = true; fetchSeq++ })

const {
  isOpen: aiOpen,
  loading: aiLoading,
  errorMsg: aiError,
  analysis: aiAnalysis,
  metaLabel: aiMeta,
  runRequest: runAiRequest,
  closeModal: closeAiModal,
} = useAiAdvisoryModal()

function analyzeVisibleLogs() {
  if (props.isViewer || !props.serverId || filteredLines.value.length === 0) return
  let logText = filteredLines.value.slice(-150).map(x => x.text).join('\n')
  if (logText.length > 11500) {
    logText = logText.slice(-11500)
  }
  runAiRequest(`/api/servers/${props.serverId}/ai-log-analyze`, {
    source: selectedSource.value || 'system',
    log_text: logText,
  })
}
</script>
