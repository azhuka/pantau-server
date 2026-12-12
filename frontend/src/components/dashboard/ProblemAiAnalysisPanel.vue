<template>
  <div class="space-y-2.5 border-t border-gray-800/80 pt-3">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div class="text-cyan-300 font-bold uppercase text-[11px] flex items-center gap-1.5">
        <svg class="w-3.5 h-3.5 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
          <circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/>
        </svg>
        <span>AI Advisor</span>
        <span v-if="metaLabel" class="text-[10px] font-normal text-gray-500 normal-case">({{ metaLabel }})</span>
      </div>

      <button
        type="button"
        @click="runAnalysis(!!result)"
        :disabled="isActionDisabled"
        :style="isActionDisabled ? 'opacity: 0.38; cursor: not-allowed;' : ''"
        :title="disabledReason || 'For action recommendations and remediation guidance only'"
        class="px-2.5 py-1 rounded bg-cyan-900/60 border border-cyan-500/40 text-cyan-200 hover:bg-cyan-800/70 text-[11px] font-bold transition flex items-center gap-1.5"
        :class="isActionDisabled ? '' : 'cursor-pointer'"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <span>{{ loading ? 'Analyzing...' : (result ? 'Re-analyze' : 'Analyze with AI') }}</span>
      </button>
    </div>

    <div v-if="errorMsg" class="p-2.5 rounded bg-rose-950/50 border border-rose-800 text-rose-300 text-[11px]">
      {{ errorMsg }}
    </div>

    <div v-if="loading && !result" class="p-3 rounded bg-noc-void border border-gray-800 text-gray-400 text-[11px] font-mono">
      Gathering redacted telemetry and analyzing incident patterns...
    </div>

    <div v-if="result" class="space-y-3 bg-noc-void p-3 rounded border border-cyan-900/40">
      <p v-if="result.summary" class="text-gray-200 leading-relaxed">{{ result.summary }}</p>

      <div v-if="result.root_causes?.length" class="space-y-1.5">
        <div class="text-[10px] font-bold uppercase text-amber-400">Possible Root Causes</div>
        <div v-for="(rc, idx) in result.root_causes" :key="idx" class="p-2 rounded bg-noc-surface border border-gray-800 space-y-1">
          <div class="flex items-center gap-2">
            <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase" :class="likelihoodClass(rc.likelihood)">{{ rc.likelihood }}</span>
            <span class="text-gray-200 font-semibold">{{ rc.cause }}</span>
          </div>
          <div v-if="rc.evidence" class="text-[11px] text-gray-400">Evidence: {{ rc.evidence }}</div>
        </div>
      </div>

      <div v-if="result.impacts?.length" class="space-y-1">
        <div class="text-[10px] font-bold uppercase text-rose-400">Operational Impacts</div>
        <ul class="list-disc list-inside text-gray-300 space-y-0.5 text-[11px]">
          <li v-for="(imp, idx) in result.impacts" :key="idx">{{ imp }}</li>
        </ul>
      </div>

      <div v-if="result.solutions?.length" class="space-y-1.5">
        <div class="text-[10px] font-bold uppercase text-emerald-400">Recommended Solutions (Ordered)</div>
        <div v-for="sol in result.solutions" :key="sol.order" class="p-2 rounded bg-noc-surface border border-gray-800 space-y-1.5">
          <div class="flex items-center justify-between gap-2">
            <span class="text-gray-100 font-bold">{{ sol.order }}. {{ sol.title }}</span>
            <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase" :class="riskClass(sol.risk)">{{ sol.risk }} risk</span>
          </div>
          <div class="text-[11px] text-gray-300 leading-relaxed">{{ sol.steps }}</div>
          <div v-if="sol.suggested_command" class="mt-1">
            <div class="flex items-center justify-between text-[10px] text-gray-500 mb-0.5">
              <span>Suggested Command (Manual Copy)</span>
              <button type="button" @click="copyCmd(sol.suggested_command, sol.order)" class="text-cyan-400 hover:text-cyan-300 font-bold cursor-pointer">
                {{ copiedOrder === sol.order ? 'Copied' : 'Copy' }}
              </button>
            </div>
            <pre class="bg-noc-void p-2 rounded text-cyan-300 border border-cyan-900/50 font-mono text-[11px] overflow-x-auto select-text">{{ sol.suggested_command }}</pre>
          </div>
        </div>
      </div>

      <!-- Follow-up Q&A -->
      <div class="pt-2 border-t border-gray-800 space-y-2">
        <div class="flex gap-2">
          <input
            v-model="question"
            type="text"
            maxlength="600"
            placeholder="Ask a follow-up question about this incident..."
            @keyup.enter="askFollowUp"
            class="flex-1 px-2.5 py-1.5 rounded bg-noc-surface border border-gray-800 text-gray-200 text-[11px] focus:border-cyan-500 focus:outline-none select-text"
          />
          <button
            type="button"
            @click="askFollowUp"
            :disabled="asking || !question.trim() || isViewer"
            class="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 disabled:opacity-40 text-gray-200 text-[11px] font-bold cursor-pointer"
          >
            {{ asking ? 'Asking...' : 'Ask AI' }}
          </button>
        </div>
        <div v-if="answer" class="p-2.5 rounded bg-noc-surface border border-cyan-900/40 text-gray-200 text-[11px] leading-relaxed whitespace-pre-wrap select-text">
          {{ answer }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { apiFetch } from '../../utils/api'

const props = defineProps({
  problemId: { type: Number, required: true },
  isViewer: { type: Boolean, default: false },
})

const aiReady = ref(true)
const loading = ref(false)
const asking = ref(false)
const errorMsg = ref('')
const result = ref(null)
const metaLabel = ref('')
const copiedOrder = ref(null)
const question = ref('')
const answer = ref('')

const disabledReason = computed(() => {
  if (props.isViewer) return 'Viewer accounts cannot trigger AI analysis'
  if (!aiReady.value) return 'AI Advisor is not enabled or configured in Master Control Settings'
  return ''
})

const isActionDisabled = computed(() => loading.value || !!disabledReason.value)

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

async function runAnalysis(forceRefresh = false) {
  if (isActionDisabled.value) return
  loading.value = true
  errorMsg.value = ''
  try {
    const suffix = forceRefresh ? '?force_refresh=true' : ''
    const res = await apiFetch(`/api/problems/${props.problemId}/ai-analyze${suffix}`, { method: 'POST' })
    const data = await parseJsonSafe(res)
    if (!res.ok) throw new Error(data.detail || 'AI analysis failed')
    result.value = data.analysis
    metaLabel.value = `${data.provider}/${data.model}${data.cached ? ' • cached' : ''}`
  } catch (err) {
    errorMsg.value = err.message || 'Failed to analyze incident.'
  } finally {
    loading.value = false
  }
}

async function askFollowUp() {
  const q = question.value.trim()
  if (!q || asking.value || props.isViewer) return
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

async function copyCmd(cmd, order) {
  let ok = false
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(cmd)
      ok = true
    } catch (_) {}
  }
  if (!ok) {
    const ta = document.createElement('textarea')
    ta.value = cmd
    ta.setAttribute('readonly', '')
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    try {
      ok = document.execCommand('copy')
    } catch (_) {}
    document.body.removeChild(ta)
  }
  if (ok) {
    copiedOrder.value = order
    setTimeout(() => { copiedOrder.value = null }, 1800)
  }
}

function likelihoodClass(lvl) {
  if (lvl === 'high') return 'bg-rose-950/70 text-rose-300 border border-rose-700/50'
  if (lvl === 'low') return 'bg-gray-800 text-gray-300 border border-gray-700'
  return 'bg-amber-950/70 text-amber-300 border border-amber-700/50'
}

function riskClass(risk) {
  if (risk === 'high') return 'bg-rose-950/70 text-rose-300 border border-rose-700/50'
  if (risk === 'medium') return 'bg-amber-950/70 text-amber-300 border border-amber-700/50'
  return 'bg-emerald-950/70 text-emerald-300 border border-emerald-700/50'
}

watch(() => props.problemId, () => {
  result.value = null
  errorMsg.value = ''
  metaLabel.value = ''
  question.value = ''
  answer.value = ''
})

onMounted(checkStatus)
</script>
