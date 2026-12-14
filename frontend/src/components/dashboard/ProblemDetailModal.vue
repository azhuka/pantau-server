<template>
  <div
    v-if="isOpen && problem"
    id="problem-detail-modal"
    class="fixed inset-0 z-[30000] bg-black/85 flex items-center justify-center p-4 select-none"
  >
    <div class="noc-panel rounded-lg max-w-2xl w-full max-h-[90vh] flex flex-col shadow-lg border border-slate-700/80">

      <!-- Header -->
      <div class="p-4 border-b border-gray-800 flex items-center justify-between shrink-0 bg-noc-surface">
        <div class="flex items-center gap-2">
          <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
          </svg>
          <h2 class="text-xs font-bold text-cyan-300 uppercase tracking-wider">{{ t('pdm_title') }}</h2>
        </div>
        <div class="flex items-center gap-2">
          <span v-if="isClosed" class="text-[10px] px-2 py-0.5 rounded font-bold uppercase bg-emerald-950/70 text-emerald-300 border border-emerald-700/60">
            CLOSED
          </span>
          <span class="text-[10px] px-2 py-0.5 rounded font-bold uppercase" :class="sevBadgeClass">
            {{ t(`sev_${(problem.severity || 'info') === 'average' ? 'critical' : (problem.severity || 'info')}`) || ((problem.severity || 'info') === 'average' ? 'CRITICAL' : problem.severity) }}
          </span>
          <button
            type="button"
            class="p-1 text-gray-400 hover:text-white rounded hover:bg-gray-800/70 transition-colors cursor-pointer"
            title="Close"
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
      <div class="p-5 overflow-y-auto space-y-4 text-xs flex-1">
        <!-- Target Host & Message -->
        <div class="p-3 rounded-lg bg-cyan-950/20 border border-cyan-900/40">
          <div class="text-[11px] text-gray-400 uppercase font-bold">{{ t('pdm_target_host') }}</div>
          <div class="text-sm font-bold text-cyan-300 mt-0.5">{{ problem.hostname || problem.probe_name || (problem.server_id ? `Server #${problem.server_id}` : 'Endpoint') }}</div>
          <div class="text-xs text-gray-200 mt-1 font-medium leading-relaxed">{{ formatIncidentMessage(problem, locale) }}</div>
          <div v-if="aiAnalysis?.summary" class="mt-2 p-2.5 rounded bg-noc-void border border-noc-border text-xs text-noc-text leading-relaxed">
            {{ aiAnalysis.summary }}
          </div>
          <div v-if="isClosed" class="mt-2 px-2.5 py-1.5 rounded bg-emerald-950/40 border border-emerald-700/50 text-[11px] text-emerald-300 space-y-1">
            <div class="flex items-center justify-between flex-wrap gap-2">
              <span class="font-bold">Incident Closed / Resolved</span>
              <span class="text-emerald-400/90">Resolved at: {{ formatIncidentTime(problem.resolved_at) }}</span>
            </div>
            <div v-if="problem.resolved_note" class="text-[11px] text-emerald-200/80">{{ problem.resolved_note }}</div>
          </div>
        </div>

        <!-- 1. Root Cause -->
        <div class="space-y-1">
          <div class="text-amber-400 font-bold uppercase text-[11px] flex items-center gap-1.5">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
            <span>{{ t('pdm_root_cause') }}</span>
          </div>
          <div v-if="aiAnalysis?.root_causes?.length" class="space-y-1.5 bg-noc-void p-3 rounded border border-noc-border">
            <div v-for="(rc, idx) in aiAnalysis.root_causes" :key="idx" class="p-2 rounded bg-noc-surface border border-noc-border space-y-1">
              <div class="flex items-center gap-2">
                <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase" :class="likelihoodClass(rc.likelihood)">{{ rc.likelihood }}</span>
                <span class="text-noc-text font-semibold">{{ rc.cause }}</span>
              </div>
              <div v-if="rc.evidence" class="text-[11px] text-noc-muted">Evidence: {{ rc.evidence }}</div>
            </div>
          </div>
          <p v-else class="text-gray-300 leading-relaxed bg-noc-void p-3 rounded border border-gray-800">{{ rootCauseText }}</p>
          <div v-if="preOfflineSignals.length" class="mt-2 p-2.5 rounded bg-amber-950/30 border border-amber-700/50 text-[11px] text-amber-200 space-y-1">
            <div class="font-bold uppercase text-amber-300 text-[10px]">Pre-Disconnect Telemetry</div>
            <div v-for="(sig, idx) in preOfflineSignals" :key="idx">{{ sig }}</div>
          </div>
        </div>

        <!-- 2. Operational Impact -->
        <div class="space-y-1">
          <div class="text-rose-400 font-bold uppercase text-[11px] flex items-center gap-1.5">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/></svg>
            <span>{{ t('pdm_operational_impact') }}</span>
          </div>
          <ul v-if="aiAnalysis?.impacts?.length" class="list-disc list-inside bg-noc-void p-3 rounded border border-noc-border text-noc-sub space-y-1 leading-relaxed">
            <li v-for="(imp, idx) in aiAnalysis.impacts" :key="idx">{{ imp }}</li>
          </ul>
          <p v-else class="text-gray-300 leading-relaxed bg-noc-void p-3 rounded border border-gray-800">{{ impactText }}</p>
        </div>

        <!-- 3. Recommendations & CLI -->
        <div class="space-y-1">
          <div class="text-emerald-400 font-bold uppercase text-[11px] flex items-center gap-1.5">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
            <span>{{ t('pdm_recommendations') }}</span>
          </div>
          <div v-if="aiAnalysis?.solutions?.length" class="bg-noc-void p-3 rounded border border-noc-border space-y-2">
            <div v-for="sol in aiAnalysis.solutions" :key="sol.order" class="p-2.5 rounded bg-noc-surface border border-noc-border space-y-1.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-noc-text font-bold">{{ sol.order }}. {{ sol.title }}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase" :class="riskClass(sol.risk)">{{ sol.risk }} risk</span>
              </div>
              <div class="text-[11px] text-noc-sub leading-relaxed">{{ sol.steps }}</div>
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
          <div v-else class="bg-noc-void p-3 rounded border border-gray-800 space-y-2">
            <p class="text-gray-300 leading-relaxed">{{ formatIncidentTip(problem, locale) || recommendationText }}</p>
            <div v-if="cliCommand" class="mt-2">
              <div class="flex items-center justify-between text-[10px] text-gray-500 mb-1">
                <span>{{ t('pdm_cli_label') }}</span>
                <button @click="copyCli" class="text-cyan-400 hover:text-cyan-300 transition cursor-pointer font-bold">
                  {{ copied ? t('pdm_cmd_copied') : t('pdm_copy_cmd') }}
                </button>
              </div>
              <pre class="bg-noc-void p-2 rounded text-cyan-300 border border-cyan-900/60 font-mono text-[11px] overflow-x-auto">{{ cliCommand }}</pre>
            </div>
          </div>
        </div>

        <!-- AI Controls & Follow-up -->
        <ProblemAiAnalysisPanel
          v-if="problem.id"
          :problem-id="problem.id"
          :initial-status="problem.ai_status || ''"
          :initial-error="problem.ai_error || ''"
          :initial-analysis="problem.ai_analysis || null"
          :is-viewer="isViewer"
          @update:ai-state="onAiStateUpdate"
        />

        <!-- Technical Telemetry Snapshot -->
        <div class="space-y-1.5">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">
            Technical Telemetry
          </div>
          <div class="bg-noc-void p-3 rounded border border-gray-800 grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-[11px]">
            <div>
              <div class="text-gray-500">Target</div>
              <div class="text-gray-200 font-bold truncate">{{ problem.hostname || problem.probe_name || (problem.server_id ? `Server #${problem.server_id}` : 'Endpoint') }}</div>
            </div>
            <div>
              <div class="text-gray-500">Severity</div>
              <div class="text-gray-200 font-bold uppercase">{{ problem.severity || 'warning' }}</div>
            </div>
            <div>
              <div class="text-gray-500">Incident Key</div>
              <div class="text-cyan-300 font-mono truncate" :title="problem.key">{{ problem.key || '-' }}</div>
            </div>
            <div>
              <div class="text-gray-500">Status</div>
              <div class="font-bold" :class="isClosed ? 'text-emerald-400' : (problem.is_ignored ? 'text-amber-400' : (problem.acknowledged_by ? 'text-emerald-400' : 'text-rose-400'))">
                {{ isClosed ? 'CLOSED' : (problem.is_ignored ? 'IGNORED' : (problem.acknowledged_by ? `ACKNOWLEDGED (${problem.acknowledged_by})` : 'ACTIVE')) }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Actions Footer -->
      <div class="p-4 border-t border-gray-800 flex flex-wrap items-center justify-between gap-2 shrink-0 bg-noc-surface">
        <div class="flex flex-wrap items-center gap-2">
          <button
            v-if="problem.probe_id && !insideWorkspace"
            @click="$emit('open-endpoint-history', problem)"
            class="px-3 py-1.5 rounded bg-gray-800 text-gray-200 hover:bg-gray-700 hover:text-white text-xs font-bold transition cursor-pointer"
            title="Open Endpoint History & Latency Chart"
          >
            Endpoint History
          </button>
          <button
            v-else-if="problem.server_id && !insideWorkspace"
            @click="$emit('open-server', problem.server_id)"
            class="inline-flex items-center gap-1.5 whitespace-nowrap px-3 py-1.5 rounded bg-gray-800 border border-gray-700 text-gray-200 hover:bg-gray-700 hover:text-white text-xs font-bold transition cursor-pointer"
            :title="t('pdm_btn_open_workspace_tooltip')"
          >
            <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
            <span>{{ t('pdm_btn_open_workspace') }}</span>
          </button>

          <button
            v-if="!isViewer && !isClosed && !problem.acknowledged_by && !problem.is_ignored"
            @click="$emit('ack-problem', problem.id)"
            class="inline-flex items-center gap-1.5 whitespace-nowrap px-3 py-1.5 rounded bg-emerald-950/60 border border-emerald-500/40 text-emerald-300 hover:bg-emerald-900/70 text-xs font-bold transition cursor-pointer"
            title="Acknowledge this incident"
          >
            <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
            <span>Acknowledge</span>
          </button>

          <button
            v-if="!isViewer && !isClosed && !problem.is_ignored"
            @click="$emit('ignore-problem', problem)"
            class="inline-flex items-center gap-1.5 whitespace-nowrap px-3 py-1.5 rounded bg-amber-950/50 border border-amber-500/40 text-amber-300 hover:bg-amber-900/70 text-xs font-bold transition cursor-pointer"
            title="Ignore this incident temporarily or permanently"
          >
            <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><line x1="2" y1="2" x2="22" y2="22"/></svg>
            <span>Ignore Incident</span>
          </button>
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <template v-if="!isViewer && !isClosed && isSshProblem">
            <button
              @click="$emit('approve-ssh', problem)"
              class="inline-flex items-center gap-1.5 whitespace-nowrap px-3 py-1.5 rounded bg-emerald-950/70 border border-emerald-500/50 text-emerald-300 hover:bg-emerald-800/80 hover:text-white text-xs font-bold transition cursor-pointer"
              title="Approve this SSH user and IP as trusted so it no longer triggers incidents"
            >
              <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>
              <span>Approve SSH</span>
            </button>

            <button
              @click="$emit('terminate-ssh', problem)"
              class="inline-flex items-center gap-1.5 whitespace-nowrap px-3 py-1.5 rounded bg-rose-950/70 border border-rose-500/50 text-rose-300 hover:bg-rose-800/80 hover:text-white text-xs font-bold transition cursor-pointer"
              title="Immediately kill this remote SSH session (terminates user connection)"
            >
              <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
              <span>Terminate Session</span>
            </button>

            <span class="h-5 w-px bg-gray-800 mx-0.5 hidden sm:inline-block"></span>
          </template>

          <button
            @click="$emit('close')"
            class="px-4 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white text-xs font-bold transition cursor-pointer"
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
import { copyToClipboard } from '../../utils/clipboard'
import { ref, computed } from 'vue'
import { useI18n } from '../../i18n'
import { formatIncidentMessage, formatIncidentRootCause, formatIncidentTip, formatIncidentTime, formatIncidentImpact, formatIncidentRecommendation, formatIncidentCli, parseIncidentContext, severityBadgeClass, isViewerUser } from '../../utils/formatters'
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
const isClosed = computed(() => Boolean(props.problem?.resolved_at))
const isSshProblem = computed(() => (props.problem?.key || '').startsWith('ssh_active_session:'))
const copied = ref(false)
const copiedOrder = ref(null)
const aiState = ref({ status: '', error: '', payload: null })
const aiAnalysis = computed(() => aiState.value?.payload?.analysis || props.problem?.ai_analysis?.analysis || null)
const sevBadgeClass = computed(() => severityBadgeClass(props.problem?.severity))
const incidentContext = computed(() => parseIncidentContext(props.problem))
const preOfflineSignals = computed(() => Array.isArray(incidentContext.value.pre_offline_signals) ? incidentContext.value.pre_offline_signals : [])
const rootCauseText = computed(() => formatIncidentRootCause(props.problem))
const impactText = computed(() => formatIncidentImpact(props.problem))
const recommendationText = computed(() => formatIncidentRecommendation(props.problem))
const cliCommand = computed(() => formatIncidentCli(props.problem))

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
useModalEsc(() => props.isOpen && Boolean(props.problem), () => emit('close'))
</script>