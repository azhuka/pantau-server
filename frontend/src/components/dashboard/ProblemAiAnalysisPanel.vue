<template>
  <div class="p-3.5 rounded-lg bg-noc-void border border-noc-border space-y-2.5">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div class="text-noc-accent font-bold uppercase text-[11px] flex items-center gap-1.5 flex-wrap">
        <svg class="w-3.5 h-3.5 text-noc-accent" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
          <circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/>
        </svg>
        <span>Analysis Results</span>
        <span v-if="statusBadgeText" class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase border" :class="statusBadgeClass">
          {{ statusBadgeText }}
        </span>
        <span v-if="metaLabel" class="text-[10px] font-normal text-noc-muted normal-case">({{ metaLabel }})</span>
      </div>

      <button
        type="button"
        @click="runAnalysis(!!hasResult)"
        :disabled="isActionDisabled"
        :style="isActionDisabled ? 'opacity: 0.38; cursor: not-allowed;' : ''"
        :title="disabledReason || (hasResult ? 'Re-analyze this incident using the latest host telemetry and event context' : 'Run root-cause and impact analysis for this incident')"
        class="px-2.5 py-1 rounded bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-accent text-[11px] font-bold transition flex items-center gap-1.5"
        :class="isActionDisabled ? '' : 'cursor-pointer'"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <span>{{ loading ? 'Analyzing...' : (hasResult ? 'Re-analyze' : 'Analysis') }}</span>
      </button>
    </div>

    <div v-if="errorMsg" class="p-2.5 rounded bg-noc-void border border-rose-500/40 text-rose-500 text-[11px]">
      {{ errorMsg }}
    </div>
    <div v-else-if="fallbackNotice" class="p-2 rounded bg-noc-void border border-amber-500/40 text-noc-sub text-[11px]">
      {{ fallbackNotice }}
    </div>

    <!-- Follow-up Q&A -->
    <div class="pt-1 space-y-2">
      <div class="flex gap-2">
        <input
          v-model="question"
          type="text"
          maxlength="600"
          :disabled="isViewer || !aiReady"
          placeholder="Ask a follow-up question about this incident..."
          @keyup.enter="askFollowUp"
          class="flex-1 px-2.5 py-1.5 rounded bg-noc-void border border-noc-border text-noc-text text-[11px] focus:border-noc-accent focus:outline-none select-text disabled:opacity-50"
        />
        <button
          type="button"
          @click="askFollowUp"
          :disabled="asking || !question.trim() || isViewer || !aiReady"
          :style="(asking || !question.trim() || isViewer || !aiReady) ? 'opacity: 0.38; cursor: not-allowed;' : ''"
          class="px-3 py-1.5 rounded bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-text text-[11px] font-bold cursor-pointer"
        >
          {{ asking ? 'Asking...' : 'Ask AI' }}
        </button>
      </div>
      <div v-if="answer" class="p-2.5 rounded bg-noc-void border border-noc-border text-noc-text text-[11px] leading-relaxed whitespace-pre-wrap select-text">
        {{ answer }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { apiFetch } from '../../utils/api'

const props = defineProps({
  problemId: { type: Number, required: true },
  initialStatus: { type: String, default: '' },
  initialError: { type: String, default: '' },
  initialAnalysis: { type: Object, default: null },
  isViewer: { type: Boolean, default: false },
})

const emit = defineEmits(['update:ai-state'])

const aiReady = ref(true)
const loading = ref(false)
const asking = ref(false)
const errorMsg = ref('')
const aiStatus = ref(props.initialStatus || '')
const aiError = ref(props.initialError || '')
const payload = ref(props.initialAnalysis || null)
const question = ref('')
const answer = ref('')
let pollTimer = null
let pollAttempts = 0

const hasResult = computed(() => Boolean(payload.value?.analysis))
const metaLabel = computed(() => {
  if (!payload.value?.provider) return ''
  return `${payload.value.provider}/${payload.value.model}${payload.value.cached ? ' • cached' : ''}`
})

const statusBadgeText = computed(() => {
  if (loading.value || aiStatus.value === 'pending') return 'Analyzing'
  if (hasResult.value) return 'Active'
  if (aiStatus.value === 'unavailable' || !aiReady.value) return 'Rule-based Fallback'
  if (aiStatus.value === 'failed') return 'Fallback'
  return 'Rule-based Fallback'
})

const statusBadgeClass = computed(() => {
  if (loading.value || aiStatus.value === 'pending') return 'bg-cyan-950/70 text-cyan-300 border border-cyan-700/50'
  if (hasResult.value) return 'bg-emerald-950/70 text-emerald-300 border border-emerald-700/50'
  return 'bg-amber-950/70 text-amber-300 border border-amber-700/50'
})

const fallbackNotice = computed(() => {
  if (hasResult.value || loading.value) return ''
  if (aiStatus.value === 'pending') return 'Automatic AI analysis is in progress. Showing rule-based details until ready...'
  if (aiError.value) return `Showing rule-based fallback (${aiError.value}).`
  if (!aiReady.value) return 'AI Advisor is not enabled or configured in Master Control Settings. Showing rule-based fallback.'
  return ''
})

const disabledReason = computed(() => {
  if (props.isViewer) return 'Viewer accounts cannot trigger new analysis requests'
  if (!aiReady.value) return 'AI Advisor is not enabled or configured in Master Control Settings'
  return ''
})

const isActionDisabled = computed(() => loading.value || !!disabledReason.value)

function emitState() {
  emit('update:ai-state', {
    status: aiStatus.value,
    error: aiError.value,
    payload: payload.value,
  })
}

function stopPolling() {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
}

async function checkStatus() {
  try {
    const res = await apiFetch('/api/settings/ai-advisor/status')
    if (res.ok) {
      const data = await res.json()
      aiReady.value = !!data.ready
    }
  } catch (_) {}
}

async function parseJsonSafe(res) {
  const raw = await res.text()
  try {
    return JSON.parse(raw)
  } catch (_) {
    throw new Error(raw ? `HTTP ${res.status}: ${raw.slice(0, 140)}` : `HTTP ${res.status} error`)
  }
}

async function fetchPersistedAnalysis() {
  if (!props.problemId) return
  try {
    const res = await apiFetch(`/api/problems/${props.problemId}/ai-analysis`)
    if (!res.ok) return
    const data = await parseJsonSafe(res)
    aiStatus.value = data.ai_status || ''
    aiError.value = data.ai_error || ''
    if (data.analysis_payload?.analysis) {
      payload.value = data.analysis_payload
      stopPolling()
    } else if (aiStatus.value === 'pending' && pollAttempts < 8) {
      pollAttempts += 1
      stopPolling()
      pollTimer = setTimeout(fetchPersistedAnalysis, 2500)
    }
    emitState()
  } catch (_) {}
}

async function runAnalysis(forceRefresh = false) {
  if (isActionDisabled.value) return
  loading.value = true
  errorMsg.value = ''
  try {
    const suffix = forceRefresh ? '?force_refresh=true' : ''
    const res = await apiFetch(`/api/problems/${props.problemId}/ai-analyze${suffix}`, { method: 'POST' })
    const data = await parseJsonSafe(res)
    if (!res.ok) throw new Error(data.detail || 'AI analysis failed')
    payload.value = data
    aiStatus.value = 'ready'
    aiError.value = ''
    emitState()
  } catch (err) {
    errorMsg.value = err.message || 'Failed to analyze incident.'
  } finally {
    loading.value = false
  }
}

async function askFollowUp() {
  const q = question.value.trim()
  if (!q || asking.value || props.isViewer || !aiReady.value) return
  asking.value = true
  errorMsg.value = ''
  try {
    const res = await apiFetch(`/api/problems/${props.problemId}/ai-ask`, {
      method: 'POST',
      body: JSON.stringify({ question: q }),
    })
    const data = await parseJsonSafe(res)
    if (!res.ok) throw new Error(data.detail || 'Failed to get AI answer')
    answer.value = data.answer || ''
    question.value = ''
  } catch (err) {
    errorMsg.value = err.message || 'Follow-up question failed.'
  } finally {
    asking.value = false
  }
}

watch(() => props.problemId, () => {
  stopPolling()
  pollAttempts = 0
  errorMsg.value = ''
  question.value = ''
  answer.value = ''
  aiStatus.value = props.initialStatus || ''
  aiError.value = props.initialError || ''
  payload.value = props.initialAnalysis || null
  emitState()
  fetchPersistedAnalysis()
})

onMounted(() => {
  checkStatus()
  emitState()
  fetchPersistedAnalysis()
})

onUnmounted(stopPolling)
</script>
