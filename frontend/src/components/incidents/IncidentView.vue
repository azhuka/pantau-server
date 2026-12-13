<template>
  <div class="space-y-6 select-none">
    <!-- Top Header Bar -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-2 border-b border-noc-border">
      <div>
        <h2 class="text-lg font-bold text-noc-text flex items-center gap-2 tracking-wide uppercase">
          <span>{{ t('inc_title') }}</span>
        </h2>
        <p class="text-xs text-noc-muted mt-1 max-w-2xl leading-relaxed">
          {{ t('inc_subtitle') }}
        </p>
      </div>

      <div class="flex items-center gap-2 flex-wrap">
        <!-- AI Assets Briefing -->
        <button
          type="button"
          @click="openAssetsBriefing(false)"
          :disabled="isViewer"
          :style="isViewer ? 'opacity: 0.38; cursor: not-allowed;' : ''"
          :title="isViewer ? 'Viewer accounts cannot trigger AI briefing' : 'Generate read-only AI briefing across all visible assets and active incidents'"
          class="px-2.5 py-1.5 rounded-md bg-cyan-950/60 border border-cyan-500/40 hover:bg-cyan-900/70 text-cyan-200 font-semibold text-xs transition flex items-center gap-1.5"
          :class="isViewer ? '' : 'cursor-pointer'"
        >
          <svg class="w-3.5 h-3.5 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
          </svg>
          <span>AI Assets Briefing</span>
        </button>

        <!-- Export Incidents CSV -->
        <button
          type="button"
          @click="downloadIncidentsCsv"
          class="px-2.5 py-1.5 rounded-md bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-sub hover:text-noc-text font-semibold text-xs transition cursor-pointer flex items-center gap-1.5"
          title="Export incidents (CSV)"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          <span>Export CSV</span>
        </button>

        <!-- Auto-Fix Policy Button -->
        <button
          v-if="canManageThresholds"
          @click="showAutoFixModal = true"
          class="px-3 py-1.5 rounded-md bg-noc-void border font-semibold text-xs transition cursor-pointer flex items-center gap-2 hover:brightness-110"
          style="border-color: var(--status-ok-border); color: var(--status-ok-text);"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>
          </svg>
          <span>{{ t('inc_btn_autofix_policy') }}</span>
        </button>

        <!-- Global Thresholds Button -->
        <button
          v-if="canManageThresholds"
          @click="showThresholdModal = true"
          class="px-3 py-1.5 rounded-md bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-accent font-semibold text-xs transition cursor-pointer flex items-center gap-2"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
          </svg>
          <span>{{ t('inc_btn_thresholds') }}</span>
        </button>

        <!-- Refresh Button -->
        <button
          @click="refreshAll"
          class="p-1.5 rounded-md bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-sub hover:text-noc-text transition cursor-pointer"
          :title="t('dash_sync_tooltip') || 'Refresh'"
        >
          <svg class="w-4 h-4" :class="{ 'animate-spin': loading }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/>
          </svg>
        </button>
      </div>
    </div>

    <!-- Early-Warning Potential Risks -->
    <PotentialRisksPanel
      :risks="potentialRisks"
      :can-manage="canManageThresholds"
      @open-workspace="handleOpenWorkspace"
      @dismiss-risk="handleDismissRisk"
    />

    <!-- Table 1: Insiden Aktif (Active Physical Incidents) -->
    <ActiveIncidentsTable
      :problems="activeProblems"
      :servers="servers"
      :current-user="currentUser"
      @ack="handleAck"
      @unignore="handleUnignore"
      @open-ignore-modal="openIgnoreModal"
      @open-approve-ssh="openApproveSshModal"
      @run-auto-fix="handleRunAutoFix"
      @open-workspace="handleOpenWorkspace"
      @open-detail="openIncidentDetail"
    />

    <!-- Table 2: Riwayat Insiden Teratasi (Resolved Incidents & MTTR Analytics) -->
    <ResolvedIncidentsTable
      :problems="resolvedProblems"
      :servers="servers"
      :stats="stats.resolved"
      v-model:period="resolvedPeriod"
      v-model:start-date="resolvedStartDate"
      v-model:end-date="resolvedEndDate"
      @open-workspace="handleOpenWorkspace"
      @open-detail="openIncidentDetail"
    />

    <!-- Modal 1: Ignore Incident Modal -->
    <IgnoreIncidentModal
      :is-open="showIgnoreModal"
      :problem="selectedProblem"
      :current-user="currentUser"
      @close="showIgnoreModal = false"
      @ignored="onIgnored"
    />

    <!-- Modal 1b: Approve SSH Access Modal -->
    <ApproveSshModal
      :is-open="showApproveSshModal"
      :problem="approveSshProblem"
      :current-user="currentUser"
      @close="showApproveSshModal = false"
      @approved="refreshAll"
    />

    <!-- Modal 2: Global Alert Thresholds Modal -->
    <IncidentThresholdModal
      :is-open="showThresholdModal"
      :thresholds="thresholds"
      :current-user="currentUser"
      @close="showThresholdModal = false"
      @saved="onThresholdsSaved"
    />

    <AutoFixPolicyModal
      :is-open="showAutoFixModal"
      :policy="autoFixPolicy"
      @close="showAutoFixModal = false"
      @saved="onAutoFixPolicySaved"
    />

    <EndpointHistoryModal :probe="historyProbe" @close="historyProbe = null" />
    <NetworkDeviceDetailModal
      :is-open="Boolean(activeNetworkDeviceId)"
      :device-id="activeNetworkDeviceId"
      :can-manage="canManageThresholds"
      @close="activeNetworkDeviceId = null"
      @updated="refreshAll"
    />

    <AiAdvisoryModal
      :is-open="aiOpen"
      title="AI Assets Briefing"
      :loading="aiLoading"
      :error-msg="aiError"
      :analysis="aiAnalysis"
      :meta-label="aiMeta"
      :allow-refresh="!isViewer"
      @close="closeAiModal"
      @refresh="openAssetsBriefing(true)"
    />
  </div>
</template>

<script setup>
import { useI18n } from '../../i18n'
import { useIncidentView } from '../../utils/useIncidentView'
import { exportCsv } from '../../utils/exportReports'
import { formatIncidentMessage } from '../../utils/formatters'
import ActiveIncidentsTable from './ActiveIncidentsTable.vue'
import PotentialRisksPanel from './PotentialRisksPanel.vue'
import ResolvedIncidentsTable from './ResolvedIncidentsTable.vue'
import IgnoreIncidentModal from './modals/IgnoreIncidentModal.vue'
import ApproveSshModal from './modals/ApproveSshModal.vue'
import IncidentThresholdModal from './modals/IncidentThresholdModal.vue'
import AutoFixPolicyModal from './modals/AutoFixPolicyModal.vue'
import EndpointHistoryModal from '../assets/modals/EndpointHistoryModal.vue'
import NetworkDeviceDetailModal from '../assets/modals/NetworkDeviceDetailModal.vue'
import AiAdvisoryModal from '../common/AiAdvisoryModal.vue'
import { computed, ref } from 'vue'
import { useAiAdvisoryModal } from '../../utils/useAiAdvisoryModal'

const { t, locale } = useI18n()

const props = defineProps({
  servers: { type: Array, default: () => [] },
  currentUser: { type: Object, default: null }
})

const emit = defineEmits(['open-workspace'])
const isViewer = computed(() => props.currentUser?.role === 'viewer')
const {
  isOpen: aiOpen,
  loading: aiLoading,
  errorMsg: aiError,
  analysis: aiAnalysis,
  metaLabel: aiMeta,
  runRequest: runAiRequest,
  closeModal: closeAiModal,
} = useAiAdvisoryModal()

function openAssetsBriefing(forceRefresh = false) {
  if (isViewer.value) return
  const suffix = forceRefresh ? '?force_refresh=true' : ''
  runAiRequest(`/api/problems/ai-briefing${suffix}`)
}

const showApproveSshModal = ref(false)
const approveSshProblem = ref(null)
function openApproveSshModal(prob) {
  approveSshProblem.value = prob
  showApproveSshModal.value = true
}

const {
  activeProblems, resolvedProblems, potentialRisks, stats, thresholds, autoFixPolicy,
  resolvedPeriod, resolvedStartDate, resolvedEndDate, loading,
  showIgnoreModal, selectedProblem, showThresholdModal, showAutoFixModal, historyProbe, activeNetworkDeviceId, canManageThresholds,
  refreshAll, handleAck, handleUnignore, openIgnoreModal, onIgnored, onThresholdsSaved, onAutoFixPolicySaved, handleRunAutoFix, handleDismissRisk, handleOpenWorkspace, openIncidentDetail,
} = useIncidentView({ props, emit })

function fmtCsvTs(iso) {
  if (!iso) return ''
  return String(iso).replace('T', ' ').replace(/\.\d+Z?$/, '').replace(/Z$/, '')
}

function downloadIncidentsCsv() {
  const all = [...(activeProblems.value || []), ...(resolvedProblems.value || [])]
  const headers = ['ID', 'Status', 'Severity', 'Host', 'Description', 'Started At', 'Resolved At', 'Acknowledged By', 'Ignored']
  const rows = all.map((p) => [
    p.id,
    p.resolved_at ? 'CLOSED' : 'ACTIVE',
    (p.severity || 'info').toUpperCase(),
    p.hostname || p.probe_name || `Server #${p.server_id || '-'}`,
    formatIncidentMessage(p, locale.value),
    fmtCsvTs(p.started_at),
    fmtCsvTs(p.resolved_at),
    p.acknowledged_by || '',
    p.is_ignored ? 'Yes' : 'No',
  ])
  exportCsv(`pantau-incidents-${new Date().toISOString().slice(0, 10)}.csv`, headers, rows)
}
</script>