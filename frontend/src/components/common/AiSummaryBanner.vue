<template>
  <div class="noc-panel rounded-xl p-3.5 border border-noc-border bg-noc-surface space-y-2.5">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div class="flex items-center gap-2 flex-wrap">
        <svg class="w-4 h-4 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
          <circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/>
        </svg>
        <span class="text-xs font-bold text-noc-accent uppercase tracking-wider">{{ title }}</span>
        <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase border" :class="badgeClass">
          {{ badgeText }}
        </span>
        <span v-if="metaLabel" class="text-[10px] text-noc-muted">{{ metaLabel }}</span>
      </div>

      <div class="flex items-center gap-1.5">
        <button
          v-if="hasAnalysis"
          type="button"
          @click="expanded = !expanded"
          class="px-2 py-1 rounded bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-sub hover:text-noc-text text-[11px] font-semibold transition cursor-pointer"
        >
          {{ expanded ? 'Hide Details' : 'Details' }}
        </button>
        <button
          type="button"
          @click="refreshNow"
          :disabled="isViewer || refreshing"
          :style="(isViewer || refreshing) ? 'opacity: 0.38; cursor: not-allowed;' : ''"
          :title="isViewer ? 'Viewer accounts cannot trigger new analysis requests' : 'Re-analyze immediately using the latest host telemetry and status'"
          class="px-2.5 py-1 rounded bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-accent text-[11px] font-bold transition flex items-center gap-1"
          :class="(isViewer || refreshing) ? '' : 'cursor-pointer'"
        >
          <span>{{ refreshing ? 'Analyzing...' : 'Re-analyze' }}</span>
        </button>
      </div>
    </div>

    <div v-if="errorMsg" class="p-2 rounded bg-noc-void border border-rose-500/40 text-rose-500 text-[11px]">
      {{ errorMsg }}
    </div>

    <p v-if="analysis?.summary" class="text-xs text-noc-text leading-relaxed">
      {{ analysis.summary }}
    </p>
    <p v-else-if="status === 'pending'" class="text-xs text-noc-sub">
      Automatic AI analysis is running in the background and will appear shortly...
    </p>
    <p v-else-if="status === 'unavailable'" class="text-xs text-noc-sub">
      {{ aiError || 'AI Advisor is not enabled or configured in Master Control Settings.' }}
    </p>
    <p v-else-if="status === 'failed'" class="text-xs text-rose-500">
      {{ aiError || 'Automatic AI analysis failed. Click Re-analyze to retry.' }}
    </p>

    <div v-if="expanded && analysis" class="pt-2 border-t border-noc-border grid grid-cols-1 md:grid-cols-3 gap-3 text-[11px]">
      <div v-if="analysis.root_causes?.length" class="space-y-1">
        <div class="font-bold uppercase text-amber-500 text-[10px]">Key Findings</div>
        <div v-for="(rc, idx) in analysis.root_causes" :key="idx" class="p-2 rounded bg-noc-void border border-noc-border text-noc-sub">
          <span class="font-semibold text-noc-text">{{ rc.cause }}</span>
          <div v-if="rc.evidence" class="text-noc-muted mt-0.5">{{ rc.evidence }}</div>
        </div>
      </div>
      <div v-if="analysis.impacts?.length" class="space-y-1">
        <div class="font-bold uppercase text-rose-500 text-[10px]">Operational Impacts</div>
        <ul class="list-disc list-inside p-2 rounded bg-noc-void border border-noc-border text-noc-sub space-y-0.5">
          <li v-for="(imp, idx) in analysis.impacts" :key="idx">{{ imp }}</li>
        </ul>
      </div>
      <div v-if="analysis.solutions?.length" class="space-y-1">
        <div class="font-bold uppercase text-emerald-500 text-[10px]">Recommended Actions</div>
        <div v-for="sol in analysis.solutions" :key="sol.order" class="p-2 rounded bg-noc-void border border-noc-border text-noc-sub">
          <div class="font-semibold text-noc-text">{{ sol.order }}. {{ sol.title }}</div>
          <div class="text-noc-muted mt-0.5">{{ sol.steps }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { apiFetch } from '../../utils/api'

const props = defineProps({
  endpoint: { type: String, required: true },
  title: { type: String, default: 'Analysis Results' },
  watchKey: { type: [String, Number], default: '' },
  isViewer: { type: Boolean, default: false },
  isHostOffline: { type: Boolean, default: false },
})

const status = ref('')
const aiError = ref('')
const errorMsg = ref('')
const payload = ref(null)
const refreshing = ref(false)
const expanded = ref(false)
let pollTimer = null
let pollCount = 0

const analysis = computed(() => payload.value?.analysis || null)
const hasAnalysis = computed(() => Boolean(analysis.value?.summary))
const metaLabel = computed(() => {
  if (!payload.value?.provider) return ''
  return `${payload.value.provider}/${payload.value.model}`
})

const badgeText = computed(() => {
  if (refreshing.value || status.value === 'pending') return 'Updating'
  if (hasAnalysis.value) return props.isHostOffline ? 'Cached' : 'Live'
  if (status.value === 'unavailable') return 'Unavailable'
  if (status.value === 'failed') return 'Error'
  return 'Standby'
})

const badgeClass = computed(() => {
  if (refreshing.value || status.value === 'pending') return 'bg-noc-void text-noc-accent border-noc-border'
  if (hasAnalysis.value) {
    return props.isHostOffline
      ? 'bg-noc-void text-amber-400 border-amber-500/40'
      : 'bg-noc-void text-emerald-500 border-emerald-500/40'
  }
  if (status.value === 'failed') return 'bg-noc-void text-rose-500 border-rose-500/40'
  return 'bg-noc-void text-amber-500 border-amber-500/40'
})

function stopPoll() {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
}

async function fetchCurrent() {
  if (!props.endpoint) return
  try {
    const res = await apiFetch(props.endpoint)
    if (!res.ok) return
    const data = await res.json()
    status.value = data.ai_status || ''
    aiError.value = data.ai_error || ''
    if (data.analysis_payload?.analysis) {
      payload.value = data.analysis_payload
      stopPoll()
    } else {
      payload.value = null
      if (status.value === 'pending' && pollCount < 15) {
        pollCount += 1
        stopPoll()
        pollTimer = setTimeout(fetchCurrent, 2500)
      }
    }
  } catch (_) {}
}

async function refreshNow() {
  if (props.isViewer || refreshing.value || !props.endpoint) return
  refreshing.value = true
  errorMsg.value = ''
  try {
    const res = await apiFetch(`${props.endpoint}?force_refresh=true`, { method: 'POST' })
    const raw = await res.text()
    let data = {}
    try { data = JSON.parse(raw) } catch (_) { throw new Error(raw || `HTTP ${res.status}`) }
    if (!res.ok) throw new Error(data.detail || 'AI analysis failed')
    payload.value = data
    status.value = 'ready'
    aiError.value = ''
  } catch (err) {
    errorMsg.value = err.message || 'Failed to refresh AI analysis.'
  } finally {
    refreshing.value = false
  }
}

watch(() => [props.endpoint, props.watchKey], () => {
  stopPoll()
  pollCount = 0
  errorMsg.value = ''
  payload.value = null
  status.value = ''
  aiError.value = ''
  fetchCurrent()
})

onMounted(fetchCurrent)
onUnmounted(stopPoll)
</script>
