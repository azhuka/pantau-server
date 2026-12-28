<template>
  <div class="space-y-3 font-mono">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <h3 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">
        {{ t('ws_incidents_title') }}
      </h3>
      <span class="text-xs text-gray-400">
        {{ activeCount }} active<template v-if="ignoredCount > 0"> · {{ ignoredCount }} ignored</template> · {{ closedCount }} closed
      </span>
    </div>

    <NocFilterPanel
      v-if="displayList.length > 0"
      :has-active-filters="Boolean(sevFilter || searchQuery.trim())"
      :summary-text="`${filteredProblems.length} of ${displayList.length} incidents`"
      compact
      @reset="sevFilter = ''; searchQuery = ''"
    >
      <template #fields>
        <div class="noc-filter-col">
          <label class="noc-filter-label">{{ t('flt_severity') }}</label>
          <NocSelect
            v-model="sevFilter"
            class="min-w-[140px]"
            :aria-label="t('flt_severity')"
            :options="[
              { value: '', label: t('flt_all_severities') },
              { value: 'high', label: t('sev_high') },
              { value: 'average', label: t('sev_average') },
              { value: 'warning', label: t('sev_warning') },
              { value: 'info', label: t('sev_info') },
              { value: 'ignored', label: t('inc_filter_ignored') },
            ]"
          />
        </div>
        <div class="noc-filter-col-search">
          <label class="noc-filter-label" for="ws-prob-search">{{ t('flt_search') }}</label>
          <div class="noc-filter-search-box">
            <svg class="w-3.5 h-3.5 text-gray-500 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input id="ws-prob-search" v-model="searchQuery" type="search" :placeholder="t('inc_search_placeholder')" />
          </div>
        </div>
      </template>
    </NocFilterPanel>

    <div v-if="displayList.length === 0" class="noc-panel rounded-xl p-8 text-center">
      <div class="mb-2 flex justify-center">
        <svg class="w-8 h-8 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 6 9 17l-5-5"/></svg>
      </div>
      <div class="text-xs font-semibold text-gray-200">{{ t('ws_incidents_empty') }}</div>
      <div class="text-xs text-gray-400 mt-1">{{ t('ws_incidents_normal') }}</div>
    </div>

    <div v-else-if="filteredProblems.length === 0" class="noc-panel rounded-xl p-6 text-center text-xs text-gray-400">
      {{ t('inc_empty_filtered') }}
    </div>

    <div v-else class="bg-noc-card border border-gray-800/80 rounded-xl overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="bg-noc-surface border-b border-gray-800 text-[11px] font-bold text-gray-400 uppercase tracking-wider">
              <th class="py-2.5 px-3 whitespace-nowrap">Triggered At</th>
              <th class="py-2.5 px-3 text-center whitespace-nowrap">Severity</th>
              <th class="py-2.5 px-3">Incident Description</th>
              <th class="py-2.5 px-3 whitespace-nowrap">Duration</th>
              <th class="py-2.5 px-3">Root Cause</th>
              <th class="py-2.5 px-3 text-right whitespace-nowrap">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-800/60">
            <tr
              v-for="prob in pagedProblems"
              :key="prob.id"
              class="hover:bg-gray-800/30 transition-colors"
              :class="{ 'opacity-55 bg-noc-surface/50': Boolean(prob.resolved_at), 'opacity-70': !prob.resolved_at && Boolean(prob.is_ignored) }"
            >
              <td
                class="py-2.5 px-3 text-gray-400 whitespace-nowrap"
                :title="`Started: ${prob.started_at || '-'}${prob.resolved_at ? ' | Closed: ' + prob.resolved_at : ''}`"
              >
                {{ formatIncidentTime(prob.started_at) }}
              </td>
              <td class="py-2.5 px-3 text-center whitespace-nowrap">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-extrabold uppercase border" :class="severityBadgeClass(prob.severity)">
                  {{ ((prob.severity === 'danger' ? 'high' : (prob.severity === 'critical' ? 'average' : prob.severity)) || 'info').toUpperCase() }}
                </span>
              </td>
              <td class="py-2.5 px-3 max-w-md" :class="prob.resolved_at ? 'text-gray-400' : 'text-gray-200'">
                <div class="font-medium leading-snug flex items-start gap-1.5">
                  <svg v-if="prob.resolved_at" class="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-label="Closed / Resolved"><polyline points="20 6 9 17 4 12"/></svg>
                  <span v-else class="w-2 h-2 rounded-full mt-1.5 shrink-0" :class="prob.is_ignored ? 'bg-gray-500' : severityDotClass(prob.severity)" title="Active Incident"></span>
                  <span>{{ formatIncidentMessage(prob, locale) }}</span>
                </div>
                <div class="flex items-center gap-1.5 mt-1 flex-wrap pl-3.5" v-if="prob.resolved_at || prob.acknowledged_by || prob.is_ignored">
                  <span v-if="prob.resolved_at" class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-emerald-950/50 text-emerald-300 border border-emerald-700/50" :title="prob.resolved_note || 'Resolved'">CLOSED</span>
                  <span v-if="prob.acknowledged_by" class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" :title="t('dash_acked_by', { user: prob.acknowledged_by })">ACKNOWLEDGED</span>
                  <span v-if="prob.is_ignored" class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-gray-700/60 text-gray-300 border border-gray-600" :title="prob.ignored_reason || 'Ignored'">IGNORED</span>
                </div>
              </td>
              <td class="py-2.5 px-3 text-gray-400 whitespace-nowrap">{{ formatIncidentDuration(prob.started_at, locale, prob.resolved_at) }}</td>
              <td class="py-2.5 px-3 text-gray-400 max-w-xs">
                <span class="block truncate cursor-help text-[11px]" :title="formatIncidentRootCause(prob)">{{ formatIncidentRootCause(prob) }}</span>
              </td>
              <td class="py-2.5 px-3 text-right whitespace-nowrap">
                <button
                  v-if="prob.resolved_at || isViewer"
                  type="button"
                  @click="openDetail(prob)"
                  class="w-[26px] h-[26px] min-w-[26px] p-0 inline-flex items-center justify-center rounded bg-gray-800/80 hover:bg-cyan-950 text-gray-300 hover:text-cyan-300 border border-gray-700/80 transition cursor-pointer"
                  title="Incident Details"
                 aria-label="Incident Details">
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                </button>
                <button
                  v-else
                  type="button"
                  @click.stop="toggleActDropdown(prob, $event)"
                  class="w-[26px] h-[26px] min-w-[26px] p-0 rounded bg-noc-surface hover:bg-cyan-950/60 text-cyan-300 border border-gray-700 hover:border-cyan-500 transition cursor-pointer inline-flex items-center justify-center select-none"
                  title="Incident actions"
                  aria-label="Actions"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <NocTablePagination
        v-model:page="currentPage"
        v-model:pageSize="pageSize"
        :total="filteredProblems.length"
        unitLabel="incidents"
        :pageSizeOptions="[10, 25, 50, 'all']"
      />
    </div>

    <WorkspaceProblemActionMenu
      :open-act-id="openActId"
      :active-act-prob="activeActProb"
      :act-dropdown-style="actDropdownStyle"
      :has-perm="hasPerm"
      :get-attacker-ips="getAttackerIps"
      @close="closeActDropdown"
      @open-detail="openDetail"
      @switch-tab="emit('switch-tab', $event)"
      @restart-service="mitigateRestartService"
      @terminate-ssh="emit('terminate-ssh-problem', $event)"
      @approve-ssh="openApproveSsh"
      @block-ips="mitigateBlockIps"
      @update-agent="mitigateUpdateAgent"
      @unack="unackProblem"
      @ack="emit('ack-problem', $event)"
      @unignore="unignoreProblem"
      @open-ignore="openIgnore"
    />

    <ProblemDetailModal
      :is-open="detailModalOpen"
      :problem="selectedProb"
      :current-user="currentUser"
      :inside-workspace="true"
      @close="detailModalOpen = false"
      @ack-problem="emit('ack-problem', $event); detailModalOpen = false"
      @ignore-problem="openIgnore($event); detailModalOpen = false"
      @approve-ssh="openApproveSsh($event); detailModalOpen = false"
      @terminate-ssh="emit('terminate-ssh-problem', $event); detailModalOpen = false"
      @open-server="detailModalOpen = false"
    />

    <IgnoreIncidentModal
      :is-open="ignoreModalOpen"
      :problem="selectedProb"
      :current-user="currentUser"
      @close="ignoreModalOpen = false"
      @ignored="onIgnored"
    />

    <ApproveSshModal
      :is-open="approveSshModalOpen"
      :problem="approveSshProb"
      :current-user="currentUser"
      @close="approveSshModalOpen = false"
      @approved="emit('refresh')"
    />

    <WorkspaceActionHistoryTable :server-id="serverId" :refresh-key="actionRefreshKey" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useI18n } from '../../../i18n'
import { formatIncidentMessage, formatIncidentRootCause, formatIncidentTime, formatIncidentDuration, severityBadgeClass, severityDotClass } from '../../../utils/formatters'
import { useWorkspaceProblems } from '../../../utils/useWorkspaceProblems'
import NocFilterPanel from '../../common/NocFilterPanel.vue'
import NocTablePagination from '../../common/NocTablePagination.vue'
import NocSelect from '../../common/NocSelect.vue'
import ProblemDetailModal from '../../dashboard/ProblemDetailModal.vue'
import IgnoreIncidentModal from '../../incidents/modals/IgnoreIncidentModal.vue'
import ApproveSshModal from '../../incidents/modals/ApproveSshModal.vue'
import WorkspaceActionHistoryTable from './WorkspaceActionHistoryTable.vue'
import WorkspaceProblemActionMenu from './WorkspaceProblemActionMenu.vue'

const { t, locale } = useI18n()

const props = defineProps({
  serverId: { type: Number, required: true },
  problems: { type: Array, default: () => [] },
  currentUser: { type: Object, default: null },
})

const emit = defineEmits(['terminate-ssh-problem', 'ack-problem', 'switch-tab', 'refresh'])

const {
  sevFilter, searchQuery, currentPage, pageSize,
  detailModalOpen, ignoreModalOpen, selectedProb, actionRefreshKey,
  isViewer, hasPerm, displayList, activeCount, ignoredCount, closedCount,
  filteredProblems, pagedProblems,
  openId: openActId, activeItem: activeActProb, dropdownStyle: actDropdownStyle,
  toggle: toggleActDropdown, close: closeActDropdown,
  openDetail, openIgnore, onIgnored, getAttackerIps,
  mitigateRestartService, mitigateBlockIps, mitigateUpdateAgent,
  unackProblem, unignoreProblem,
} = useWorkspaceProblems({ props, emit })

const approveSshModalOpen = ref(false)
const approveSshProb = ref(null)
function openApproveSsh(prob) {
  approveSshProb.value = prob
  approveSshModalOpen.value = true
}
</script>
