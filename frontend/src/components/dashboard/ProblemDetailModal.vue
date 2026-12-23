<template>
  <div
    v-if="isOpen && problem"
    v-show="!isMinimized"
    id="problem-detail-modal"
    class="fixed inset-0 z-[30000] bg-black/85 flex items-center justify-center p-4 select-none"
  >
    <div class="noc-panel rounded-xl max-w-4xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-noc-border-strong overflow-hidden">

      <!-- Header -->
      <div class="px-5 py-3.5 border-b border-noc-border flex items-start justify-between gap-3 shrink-0 bg-noc-surface">
        <div class="flex items-start gap-2.5 min-w-0">
          <div class="p-1.5 rounded-md bg-noc-void border border-noc-border text-noc-accent shrink-0 mt-0.5">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
            </svg>
          </div>
          <div class="min-w-0">
            <h2 class="text-xs font-bold text-noc-text tracking-wide truncate">
              INC-{{ problem.id || '?' }} &mdash; {{ headerComponentLabel }}
            </h2>
            <div class="flex items-center gap-2 text-[11px] text-noc-muted mt-0.5 flex-wrap">
              <span>{{ formatIncidentTime(problem.started_at) }}</span>
            </div>
          </div>
        </div>

        <div class="flex items-center gap-2 shrink-0">
          <span v-if="isClosed" class="text-[10px] px-2 py-0.5 rounded font-bold uppercase bg-emerald-950/70 text-emerald-300 border border-emerald-700/60">
            CLOSED
          </span>
          <span class="text-[10px] px-2 py-0.5 rounded font-bold uppercase border" :class="sevBadgeClass">
            {{ normalizedSeverityLabel }}
          </span>
          <button
            type="button"
            class="p-1.5 text-noc-muted hover:text-cyan-300 rounded-md hover:bg-noc-card transition-colors cursor-pointer"
            title="Minimize"
            aria-label="Minimize"
            @click="minimize"
          >
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
              <line x1="5" y1="12" x2="19" y2="12"/>
            </svg>
          </button>
          <button
            type="button"
            class="p-1.5 text-noc-muted hover:text-noc-text rounded-md hover:bg-noc-card transition-colors cursor-pointer"
            :title="t('pdm_btn_close_tooltip')"
            aria-label="Close"
            @click="$emit('close')"
          >
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
            </svg>
          </button>
        </div>
      </div>

      <!-- Content Sections -->
      <div class="p-4 sm:p-5 overflow-y-auto space-y-3 text-xs flex-1 bg-noc-surface/60">
        <!-- Headline & Summary -->
        <div class="space-y-1">
          <h3 class="text-sm font-bold text-noc-text leading-snug select-text">
            {{ formatIncidentMessage(problem, locale) }}
          </h3>
          <p v-if="aiAnalysis?.summary" class="text-xs text-noc-sub leading-relaxed select-text">
            {{ aiAnalysis.summary }}
          </p>
          <div v-if="isClosed" class="mt-1.5 px-3 py-1.5 rounded-lg bg-emerald-950/35 border border-emerald-700/50 text-[11px] text-emerald-300 flex items-center justify-between flex-wrap gap-2">
            <span class="font-bold">Incident Closed / Resolved<span v-if="liveProblem?.resolved_note" class="font-normal text-emerald-200/80"> &mdash; {{ liveProblem.resolved_note }}</span></span>
            <span class="text-emerald-400/90 font-mono">Resolved: {{ formatIncidentTime(liveProblem?.resolved_at) }}</span>
          </div>
          <div v-else-if="liveProblem?.is_ignored" class="mt-1.5 px-3 py-1.5 rounded-lg bg-amber-950/35 border border-amber-700/50 text-[11px] text-amber-200">
            <span class="font-bold">Incident Ignored{{ liveProblem.ignored_by ? ` by ${liveProblem.ignored_by}` : '' }}</span>
            <span v-if="liveProblem.ignored_reason" class="text-amber-200/80"> &mdash; {{ liveProblem.ignored_reason }}</span>
          </div>
        </div>

        <!-- 4-Column Metadata Strip -->
        <div class="grid grid-cols-2 md:grid-cols-4 gap-2.5">
          <div class="px-3 py-2.5 rounded-lg bg-noc-void border border-noc-border space-y-0.5 min-w-0">
            <div class="text-[10px] font-bold uppercase tracking-wider text-noc-muted">{{ t('pdm_target_host') }}</div>
            <div class="text-xs font-bold text-noc-text truncate" :title="targetHostLabel">
              {{ targetHostLabel }}
            </div>
          </div>

          <div class="px-3 py-2.5 rounded-lg bg-noc-void border border-noc-border space-y-0.5 min-w-0">
            <div class="text-[10px] font-bold uppercase tracking-wider text-noc-muted">
              {{ sourceIdentity ? 'Source IP / User' : 'Incident Key' }}
            </div>
            <div
              class="text-xs font-mono font-semibold text-noc-accent truncate select-text"
              :title="sourceIdentity || problem.key || '-'"
            >
              {{ sourceIdentity || problem.key || '-' }}
            </div>
          </div>

          <div class="px-3 py-2.5 rounded-lg bg-noc-void border border-noc-border space-y-0.5 min-w-0">
            <div class="text-[10px] font-bold uppercase tracking-wider text-noc-muted">Duration</div>
            <div class="text-xs font-mono font-bold text-noc-text truncate">
              {{ liveProblem?.started_at ? formatIncidentDuration(liveProblem.started_at, locale, liveProblem.resolved_at) : '-' }}
            </div>
          </div>

          <div class="px-3 py-2.5 rounded-lg bg-noc-void border border-noc-border space-y-0.5 min-w-0">
            <div class="text-[10px] font-bold uppercase tracking-wider text-noc-muted">Status</div>
            <div class="text-xs font-bold truncate" :class="statusTextClass" :title="statusLabel">
              {{ statusLabel }}
            </div>
          </div>
        </div>

        <!-- 1 & 2. Root Cause & Operational Impact (2-Column on Desktop) -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div class="p-3 rounded-lg bg-noc-void border border-noc-border space-y-1.5">
            <div class="text-amber-400 font-bold uppercase text-[11px] tracking-wider flex items-center gap-1.5">
              <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
              <span>{{ t('pdm_root_cause') }}</span>
            </div>
            <div v-if="aiAnalysis?.root_causes?.length" class="space-y-1.5">
              <div v-for="(rc, idx) in aiAnalysis.root_causes.slice(0, 2)" :key="idx" class="p-2 rounded bg-noc-surface border border-noc-border space-y-0.5">
                <div class="flex items-center gap-2">
                  <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase" :class="likelihoodClass(rc.likelihood)">{{ rc.likelihood }}</span>
                  <span class="text-noc-text font-semibold select-text">{{ rc.cause }}</span>
                </div>
                <div v-if="rc.evidence" class="text-[11px] text-noc-muted select-text">Evidence: {{ rc.evidence }}</div>
              </div>
            </div>
            <p v-else class="text-noc-sub leading-relaxed select-text">{{ rootCauseText }}</p>

            <div v-if="preOfflineSignals.length" class="mt-1.5 p-2 rounded bg-amber-950/30 border border-amber-700/50 text-[11px] text-amber-200 space-y-0.5">
              <div class="font-bold uppercase text-amber-300 text-[10px]">Pre-Disconnect Telemetry</div>
              <div v-for="(sig, idx) in preOfflineSignals" :key="idx" class="font-mono text-[11px]">{{ sig }}</div>
            </div>
          </div>

          <div class="p-3 rounded-lg bg-noc-void border border-noc-border space-y-1.5">
            <div class="text-rose-400 font-bold uppercase text-[11px] tracking-wider flex items-center gap-1.5">
              <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/></svg>
              <span>{{ t('pdm_operational_impact') }}</span>
            </div>
            <ul v-if="aiAnalysis?.impacts?.length" class="list-disc list-inside text-noc-sub space-y-1 leading-relaxed select-text">
              <li v-for="(imp, idx) in aiAnalysis.impacts.slice(0, 2)" :key="idx">{{ imp }}</li>
            </ul>
            <p v-else class="text-noc-sub leading-relaxed select-text">{{ impactText }}</p>
          </div>
        </div>

        <!-- 3. Recommended Response & Mitigation -->
        <div class="p-3 rounded-lg bg-noc-void border border-noc-border space-y-2">
          <div class="text-emerald-400 font-bold uppercase text-[11px] tracking-wider flex items-center gap-1.5">
            <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
            <span>Recommended Response &amp; Mitigation</span>
          </div>
          <div v-if="aiAnalysis?.solutions?.length" class="space-y-2">
            <div v-for="sol in aiAnalysis.solutions.slice(0, 2)" :key="sol.order" class="p-2.5 rounded bg-noc-surface border border-noc-border space-y-1.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-noc-text font-bold">{{ sol.order }}. {{ sol.title }}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase" :class="riskClass(sol.risk)">{{ sol.risk }} risk</span>
              </div>
              <div class="text-[11px] text-noc-sub leading-relaxed select-text">{{ sol.steps }}</div>
              <div v-if="sol.suggested_command" class="mt-1">
                <div class="flex items-center justify-between text-[10px] text-noc-muted mb-1">
                  <span>{{ t('pdm_cli_label') }}</span>
                  <button type="button" @click="copyText(sol.suggested_command, sol.order)" class="text-noc-accent hover:underline transition cursor-pointer font-bold">
                    {{ copiedOrder === sol.order ? t('pdm_cmd_copied') : t('pdm_copy_cmd') }}
                  </button>
                </div>
                <pre class="bg-noc-void p-2 rounded text-noc-accent border border-noc-border font-mono text-[11px] overflow-x-auto select-text">{{ sol.suggested_command }}</pre>
              </div>
            </div>
          </div>
          <div v-else class="space-y-2">
            <p class="text-noc-sub leading-relaxed select-text">{{ formatIncidentTip(problem, locale) || recommendationText }}</p>
            <div v-if="cliCommand" class="mt-1.5">
              <div class="flex items-center justify-between text-[10px] text-noc-muted mb-1">
                <span>{{ t('pdm_cli_label') }}</span>
                <button type="button" @click="copyCli" class="text-noc-accent hover:underline transition cursor-pointer font-bold">
                  {{ copied ? t('pdm_cmd_copied') : t('pdm_copy_cmd') }}
                </button>
              </div>
              <pre class="bg-noc-surface p-2 rounded text-noc-accent border border-noc-border font-mono text-[11px] overflow-x-auto select-text">{{ cliCommand }}</pre>
            </div>
          </div>
        </div>

        <!-- 4. AI Controls & Follow-up -->
        <ProblemAiAnalysisPanel
          v-if="problem.id"
          ref="aiPanelRef"
          :problem-id="problem.id"
          :initial-status="problem.ai_status || ''"
          :initial-error="problem.ai_error || ''"
          :initial-analysis="problem.ai_analysis || null"
          :is-viewer="isViewer"
          @update:ai-state="onAiStateUpdate"
        />

        <!-- 5. Collapsible Raw Telemetry Context (closed by default) -->
        <details v-if="rawEvidenceText" class="rounded-lg bg-noc-void border border-noc-border">
          <summary class="px-3 py-2 text-[11px] font-bold uppercase tracking-wider text-noc-muted hover:text-noc-sub cursor-pointer select-none">
            Raw Telemetry Context
          </summary>
          <pre class="px-3 pb-3 pt-1 font-mono text-[11px] text-noc-sub overflow-x-auto max-h-40 leading-relaxed select-text border-t border-noc-border">{{ rawEvidenceText }}</pre>
        </details>
      </div>

      <!-- Structured Footer: Triage Actions (Left) | Diagnostic & Modal Controls (Right) -->
      <div class="px-5 py-2.5 border-t border-noc-border flex flex-wrap items-center justify-between gap-2 shrink-0 bg-noc-surface">
        <!-- Left: Incident Triage Actions -->
        <div class="flex flex-wrap items-center gap-1.5">
          <button
            v-if="!isViewer && !isClosed && !liveProblem?.acknowledged_by && !liveProblem?.is_ignored"
            type="button"
            @click="$emit('ack-problem', problem.id)"
            class="h-[28px] inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 rounded bg-emerald-950/60 border border-emerald-500/40 text-emerald-300 hover:bg-emerald-900/70 text-[11px] font-semibold transition cursor-pointer"
            title="Acknowledge this incident"
          >
            <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
            <span>Acknowledge</span>
          </button>

          <button
            v-if="!isViewer && !isClosed && !liveProblem?.is_ignored"
            type="button"
            @click="$emit('ignore-problem', problem)"
            class="h-[28px] inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 rounded bg-amber-950/50 border border-amber-500/40 text-amber-300 hover:bg-amber-900/70 text-[11px] font-semibold transition cursor-pointer"
            title="Ignore this incident temporarily or permanently"
          >
            <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><line x1="2" y1="2" x2="22" y2="22"/></svg>
            <span>Ignore Incident</span>
          </button>

          <button
            v-if="problem.probe_id && !insideWorkspace"
            type="button"
            @click="$emit('open-endpoint-history', problem)"
            class="h-[28px] inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 rounded bg-noc-void border border-noc-border text-noc-sub hover:text-noc-text hover:border-noc-border-strong text-[11px] font-semibold transition cursor-pointer"
            title="Open Endpoint History & Latency Chart"
          >
            <span>Endpoint History</span>
          </button>
          <button
            v-else-if="problem.server_id && !insideWorkspace"
            type="button"
            @click="$emit('open-server', problem.server_id)"
            class="h-[28px] inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 rounded bg-noc-void border border-noc-border text-noc-sub hover:text-noc-text hover:border-noc-border-strong text-[11px] font-semibold transition cursor-pointer"
            :title="t('pdm_btn_open_workspace_tooltip')"
          >
            <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
            <span>{{ t('pdm_btn_open_workspace') }}</span>
          </button>

          <template v-if="!isViewer && !isClosed && isSshProblem">
            <button
              type="button"
              @click="$emit('approve-ssh', problem)"
              class="h-[28px] inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 rounded bg-emerald-950/70 border border-emerald-500/50 text-emerald-300 hover:bg-emerald-800/80 hover:text-white text-[11px] font-semibold transition cursor-pointer"
              title="Approve this SSH user and IP as trusted so it no longer triggers incidents"
            >
              <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>
              <span>Approve SSH</span>
            </button>

            <button
              type="button"
              @click="$emit('terminate-ssh', problem)"
              class="h-[28px] inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 rounded bg-rose-950/70 border border-rose-500/50 text-rose-300 hover:bg-rose-800/80 hover:text-white text-[11px] font-semibold transition cursor-pointer"
              title="Immediately kill this remote SSH session (terminates user connection)"
            >
              <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
              <span>Terminate Session</span>
            </button>
          </template>
        </div>

        <!-- Right: Analysis & Close -->
        <div class="flex flex-wrap items-center gap-1.5 ml-auto">
          <button
            v-if="problem.id"
            type="button"
            @click="aiPanelRef?.runAnalysis(!!aiPanelRef?.hasResult)"
            :disabled="Boolean(aiPanelRef?.isActionDisabled)"
            :style="aiPanelRef?.isActionDisabled ? 'opacity: 0.38; cursor: not-allowed;' : ''"
            :title="aiPanelRef?.disabledReason || (aiPanelRef?.hasResult ? 'Re-analyze this incident using the latest host telemetry and event context' : 'Run root-cause and impact analysis for this incident')"
            class="h-[28px] inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 rounded bg-cyan-950/70 border border-cyan-500/40 text-cyan-200 hover:bg-cyan-900/70 text-[11px] font-semibold transition"
            :class="aiPanelRef?.isActionDisabled ? '' : 'cursor-pointer'"
          >
            <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
            </svg>
            <span>{{ aiPanelRef?.loading ? 'Analyzing...' : (aiPanelRef?.hasResult ? 'Re-analyze' : 'Analysis') }}</span>
          </button>

          <span class="hidden sm:block h-4 w-px bg-noc-border mx-1" aria-hidden="true"></span>

          <button
            type="button"
            @click="$emit('close')"
            class="h-[28px] min-w-[76px] inline-flex items-center justify-center px-3 rounded bg-noc-void border border-noc-border-strong text-noc-text hover:bg-noc-card text-[11px] font-semibold transition cursor-pointer"
            :title="t('pdm_btn_close_tooltip')"
          >
            {{ t('pdm_btn_close') }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useModalEsc } from '../../utils/useModalEsc'
import { useModalMinimize } from '../../utils/useModalMinimize'
import { copyToClipboard } from '../../utils/clipboard'
import { ref, computed, watch, onUnmounted } from 'vue'
import { useI18n } from '../../i18n'
import { formatIncidentMessage, formatIncidentRootCause, formatIncidentTip, formatIncidentTime, formatIncidentDuration, formatIncidentImpact, formatIncidentRecommendation, formatIncidentCli, parseIncidentContext, severityBadgeClass, isViewerUser } from '../../utils/formatters'
import ProblemAiAnalysisPanel from './ProblemAiAnalysisPanel.vue'

const { t, locale } = useI18n()

const props = defineProps({
  isOpen: Boolean,
  problem: { type: Object, default: null },
  currentUser: { type: Object, default: null },
  insideWorkspace: { type: Boolean, default: false }
})

const emit = defineEmits(['close', 'open-server', 'open-endpoint-history', 'ack-problem', 'ignore-problem', 'approve-ssh', 'terminate-ssh'])

const isViewer = computed(() => isViewerUser(props.currentUser))
const liveOverrides = ref({})
const liveProblem = computed(() => (props.problem ? { ...props.problem, ...liveOverrides.value } : null))
const isClosed = computed(() => Boolean(liveProblem.value?.resolved_at))
const isSshProblem = computed(() => (liveProblem.value?.key || '').startsWith('ssh_active_session:'))
const copied = ref(false)
const copiedOrder = ref(null)
const aiPanelRef = ref(null)
const aiState = ref({ status: '', error: '', payload: null, problemState: null })
watch(() => props.problem?.id, () => {
  liveOverrides.value = {}
  aiState.value = { status: '', error: '', payload: null, problemState: null }
})
watch(() => aiState.value?.problemState, (ps) => {
  if (ps && ps.id === props.problem?.id) {
    liveOverrides.value = { ...liveOverrides.value, ...ps }
  }
})
let stateRefreshTimer = null
function stopStateRefresh() {
  if (stateRefreshTimer) {
    clearInterval(stateRefreshTimer)
    stateRefreshTimer = null
  }
}
watch(
  [() => props.isOpen, () => props.problem?.id, isClosed],
  ([open, pid, closed]) => {
    stopStateRefresh()
    if (open && pid && !closed) {
      stateRefreshTimer = setInterval(() => {
        aiPanelRef.value?.fetchPersistedAnalysis?.()
      }, 15000)
    }
  },
  { immediate: true },
)
onUnmounted(stopStateRefresh)
const aiAnalysis = computed(() => aiState.value?.payload?.analysis || props.problem?.ai_analysis?.analysis || null)
const sevBadgeClass = computed(() => severityBadgeClass(props.problem?.severity))
const incidentContext = computed(() => parseIncidentContext(props.problem))
const preOfflineSignals = computed(() => Array.isArray(incidentContext.value.pre_offline_signals) ? incidentContext.value.pre_offline_signals : [])
const rootCauseText = computed(() => formatIncidentRootCause(props.problem))
const impactText = computed(() => formatIncidentImpact(props.problem))
const recommendationText = computed(() => formatIncidentRecommendation(props.problem))
const cliCommand = computed(() => formatIncidentCli(props.problem))

const normalizedSeverityLabel = computed(() => {
  const raw = (props.problem?.severity || 'info').toLowerCase()
  const norm = raw === 'average' ? 'critical' : raw
  return t(`sev_${norm}`) || norm.toUpperCase()
})

const sevTextClass = computed(() => {
  const s = (props.problem?.severity || 'info').toLowerCase()
  if (s === 'danger') return 'text-rose-400'
  if (s === 'critical' || s === 'average') return 'text-orange-400'
  if (s === 'warning') return 'text-amber-400'
  return 'text-sky-400'
})

const headerComponentLabel = computed(() => {
  const comp = props.problem?.component
  return comp ? `${comp} Incident` : t('pdm_title')
})

const targetHostLabel = computed(() => {
  const p = props.problem
  if (!p) return '-'
  const base = p.hostname || p.probe_name || (p.server_id ? `Server #${p.server_id}` : 'Endpoint')
  return p.group_name ? `${base} (${p.group_name})` : base
})

const sourceIdentity = computed(() => {
  const ctx = incidentContext.value
  const ip = ctx.source_ip || ctx.ip || ctx.remote_ip || ''
  const user = ctx.ssh_user || ctx.user || ''
  if (ip && user) return `${user}@${ip}`
  return ip || ''
})

const statusLabel = computed(() => {
  const p = liveProblem.value
  if (!p) return '-'
  if (isClosed.value) return 'CLOSED'
  if (p.is_ignored) return 'IGNORED'
  if (p.acknowledged_by) return `ACKNOWLEDGED (${p.acknowledged_by})`
  return 'ACTIVE'
})

const statusTextClass = computed(() => {
  const p = liveProblem.value
  if (!p) return 'text-noc-muted'
  if (isClosed.value || p.acknowledged_by) return 'text-emerald-400'
  if (p.is_ignored) return 'text-amber-400'
  return 'text-rose-400'
})

const rawEvidenceText = computed(() => {
  const ctx = incidentContext.value
  if (ctx && Object.keys(ctx).length > 0) {
    return JSON.stringify(ctx, null, 2)
  }
  if (typeof props.problem?.context === 'string' && props.problem.context.trim()) {
    return props.problem.context.trim()
  }
  return ''
})

const hasStatusTriageRow = computed(() => {
  const p = props.problem
  if (!p) return false
  const canAck = !isViewer.value && !isClosed.value && !p.acknowledged_by && !p.is_ignored
  const canIgnore = !isViewer.value && !isClosed.value && !p.is_ignored
  const canNav = Boolean((p.probe_id || p.server_id) && !props.insideWorkspace)
  return canAck || canIgnore || canNav
})

function onAiStateUpdate(next) {
  aiState.value = next || { status: '', error: '', payload: null }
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

async function copyText(cmd, order) {
  if (await copyToClipboard(cmd)) {
    copiedOrder.value = order
    setTimeout(() => { copiedOrder.value = null }, 1800)
  }
}

async function copyCli() {
  if (!cliCommand.value) return
  if (await copyToClipboard(cliCommand.value)) {
    copied.value = true
    setTimeout(() => { copied.value = false }, 2000)
  }
}
const { isMinimized, minimize } = useModalMinimize({
  id: 'problem-detail',
  isOpen: () => props.isOpen && Boolean(props.problem),
  title: () => `Incident #${props.problem?.id || '?'}: ${targetHostLabel.value}`,
  subtitle: () => `${headerComponentLabel.value} · ${normalizedSeverityLabel.value}`,
  onClose: () => emit('close'),
})

useModalEsc(() => props.isOpen && Boolean(props.problem) && !isMinimized.value, () => emit('close'))
</script>