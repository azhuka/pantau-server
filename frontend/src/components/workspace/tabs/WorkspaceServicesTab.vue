<template>
  <div class="space-y-4 font-mono">
    <!-- Contextual Service Log Modal -->
    <WorkspaceServiceLogModal
      :server-id="serverId"
      :server-online="isOnline"
      :is-viewer="isViewer"
      :target="activeLogTarget"
      :available-logs="availableLogs"
      @close="logTarget = null"
      @open-full-tab="src => { logTarget = null; emit('open-logs-tab', src) }"
    />

    <!-- Service History Panel -->
    <WorkspaceServiceHistoryPanel
      v-if="activeHistoryService"
      :server-id="serverId"
      :service-id="activeHistoryService.id"
      :service-name="activeHistoryService.service_name"
      :services="monitoredServices"
      :is-online="isOnline"
      @select-service="id => { const found = monitoredServices.find(s => s.id === id); if (found) historyTarget = found }"
      @close="historyTarget = null"
    />

    <!-- Card 1: Monitored Services -->
    <WorkspaceMonitoredServicesCard
      :monitored-services="monitoredServices"
      :is-online="isOnline"
      :is-viewer="isViewer"
      :can-manage="canManage"
      v-model:show-add-form="showAddForm"
      :adding="adding"
      :add-form="addForm"
      :stale-count="staleServices.length"
      :cleaning="cleaning"
      @submit-add="submitAddService"
      @clean-stale="cleanStale"
      @select-history="ms => historyTarget = ms"
      @open-menu="openMenu"
    />

    <!-- Card 2: Systemd Services (OS Daemons) -->
    <div class="noc-panel rounded-xl p-4 space-y-3">
      <div class="flex items-center justify-between flex-wrap gap-2">
        <div class="flex items-center gap-2 flex-wrap">
          <h3 class="text-xs font-bold text-gray-100 uppercase tracking-wider">Systemd Services (OS Daemons)</h3>
          <button type="button" @click="statusFilter = 'all'" class="px-2 py-0.5 rounded border text-[11px] font-bold bg-cyan-950/50 text-cyan-300 border-cyan-800/60 cursor-pointer" title="Show all units">
            {{ (services || []).length }} units
          </button>
          <button type="button" @click="statusFilter = statusFilter === 'running' ? 'all' : 'running'" class="px-2 py-0.5 rounded border text-[11px] font-bold transition cursor-pointer" :class="statusFilter === 'running' ? 'bg-emerald-950 text-emerald-200 border-emerald-400' : 'bg-emerald-950/40 text-emerald-300 border-emerald-800/60'" title="Filter running services">
            {{ runningCount }} running
          </button>
          <button v-if="failedCount > 0" type="button" @click="statusFilter = statusFilter === 'failed' ? 'all' : 'failed'" class="px-2 py-0.5 rounded border text-[11px] font-bold transition cursor-pointer" :class="statusFilter === 'failed' ? 'bg-rose-950 text-rose-200 border-rose-400' : 'bg-rose-950/40 text-rose-300 border-rose-800/60'" title="Filter failed services">
            {{ failedCount }} failed
          </button>
        </div>

        <button
          type="button"
          :disabled="!isOnline"
          @click="emit('refresh')"
          class="w-[28px] h-[28px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
          :title="isOnline ? 'Refresh systemd units list' : 'Server offline: refresh disabled'"
         :aria-label="isOnline ? 'Refresh systemd units list' : 'Server offline: refresh disabled'">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
        </button>
      </div>

      <NocFilterPanel
        :has-active-filters="Boolean(statusFilter !== 'all' || bootFilter !== 'all' || search.trim())"
        :summary-text="`${filteredServices.length} of ${(services || []).length} units`"
        compact
        @reset="statusFilter = 'all'; bootFilter = 'all'; search = ''"
      >
        <template #fields>
          <div class="noc-filter-col-search">
            <label class="noc-filter-label" for="sysd-search-input">{{ t('flt_search') }}</label>
            <div class="noc-filter-search-box">
              <svg class="w-3.5 h-3.5 text-gray-500 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
              <input id="sysd-search-input" v-model="search" type="search" :placeholder="t('ws_services_search')" />
            </div>
          </div>
          <div class="noc-filter-col">
            <label class="noc-filter-label">{{ t('flt_status') }}</label>
            <NocSelect
              v-model="statusFilter"
              class="min-w-[155px]"
              :aria-label="t('flt_status')"
              :options="[
                { value: 'all', label: t('flt_all_statuses') },
                { value: 'running', label: 'running (active)' },
                { value: 'exited', label: 'exited (active)' },
                { value: 'failed', label: 'failed' },
                { value: 'inactive', label: 'inactive (stopped)' },
              ]"
            />
          </div>
          <div class="noc-filter-col">
            <label class="noc-filter-label">{{ t('flt_boot') }}</label>
            <NocSelect
              v-model="bootFilter"
              class="min-w-[145px]"
              :aria-label="t('flt_boot')"
              :options="[
                { value: 'all', label: t('flt_all_boot') },
                { value: 'enabled', label: 'enabled (auto)' },
                { value: 'disabled', label: 'disabled (manual)' },
                { value: 'static', label: 'static / masked' },
              ]"
            />
          </div>
        </template>
      </NocFilterPanel>

      <div class="overflow-x-auto max-h-[420px]">
        <table class="w-full text-left text-xs border-collapse">
          <thead class="sticky top-0 bg-noc-surface z-10 border-b border-cyan-500/20 text-gray-400 font-bold tracking-wider">
            <tr>
              <th class="py-2 px-3 cursor-pointer" @click="toggleSort('name')">Unit Name ↕</th>
              <th class="py-2 px-3 cursor-pointer" @click="toggleSort('status')">Status ↕</th>
              <th class="py-2 px-3">Sub-State</th>
              <th class="py-2 px-3 cursor-pointer" @click="toggleSort('boot')">Boot ↕</th>
              <th class="py-2 px-3">Memory</th>
              <th class="py-2 px-3">Description</th>
              <th class="py-2 px-3 text-center">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-800/40">
            <tr v-if="paginatedServices.length === 0">
              <td colspan="7" class="py-8 text-center text-gray-500 italic">No service units match the selected filters.</td>
            </tr>
            <tr v-for="(svc, idx) in paginatedServices" :key="(svc.name || svc.unit) + idx" class="hover:bg-cyan-950/20">
              <td class="py-2 px-3 font-semibold text-gray-200 whitespace-nowrap">{{ svc.name || svc.unit }}</td>
              <td class="py-2 px-3 whitespace-nowrap">
                <span class="px-2 py-0.5 rounded text-[10px] uppercase font-bold" :class="svcBadgeClass(svc)">
                  {{ svc.active || svc.status || svc.sub || 'unknown' }}
                </span>
              </td>
              <td class="py-2 px-3 text-gray-400 whitespace-nowrap text-[11px]">{{ svc.sub || '-' }}</td>
              <td class="py-2 px-3 text-gray-400 whitespace-nowrap text-[11px]">{{ svc.boot || '-' }}</td>
              <td class="py-2 px-3 text-gray-400 whitespace-nowrap text-[11px]">{{ svc.memory || '-' }}</td>
              <td class="py-2 px-3 text-gray-400 truncate max-w-xs" :title="svc.description || ''">{{ svc.description || '-' }}</td>
              <td class="py-2 px-3 text-center">
                <button
                  v-if="isViewer || !canManage"
                  type="button"
                  @click="openLogs({ unit: svc.name || svc.unit, status: svc.sub || svc.status || svc.active, port: svc.port })"
                  class="w-[26px] h-[26px] min-w-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 inline-flex items-center justify-center cursor-pointer"
                  :title="`View logs for ${svc.name || svc.unit}`"
                 :aria-label="`View logs for ${svc.name || svc.unit}`">
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
                </button>
                <button
                  v-else
                  type="button"
                  @click.stop="openMenu('systemd', svc, $event)"
                  class="w-[26px] h-[26px] min-w-[26px] p-0 rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 hover:border-cyan-600/50 text-gray-300 hover:text-cyan-300 transition cursor-pointer inline-flex items-center justify-center"
                  :title="`Actions for ${svc.name || svc.unit}`"
                  aria-label="Actions"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <NocTablePagination v-model:page="currentPage" v-model:pageSize="pageSize" :total="filteredServices.length" unitLabel="services" :pageSizeOptions="[10, 25, 50, 100, 'all']" />
    </div>

    <WorkspaceServiceActionMenu
      :menu-target="menuTarget"
      :menu-kind="menuKind"
      :dropdown-style="dropdownStyle"
      :is-online="isOnline"
      :is-unit-active="isUnitActive"
      :is-protected="isProtected"
      :has-systemd-unit="hasSystemdUnit"
      @exec="execSvc"
      @open-logs="openLogs"
      @select-history="ms => { historyTarget = ms; menuTarget = null }"
      @ignore="openIgnoreModal"
      @unignore="unignoreService"
      @delete="deleteMonitoredService"
      @purge="openPurgeModal"
    />

    <WorkspaceIgnoreServiceModal
      :server-id="serverId"
      :service="ignoreTarget"
      @close="ignoreTarget = null"
      @done="payload => emit('monitored-updated', payload)"
    />

    <WorkspacePurgeServiceModal
      :server-id="serverId"
      :service="purgeTarget"
      @close="purgeTarget = null"
      @done="payload => { emit('monitored-updated', payload); emit('refresh') }"
    />
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { apiJson } from '../../../utils/api'
import { useI18n } from '../../../i18n'
import { useWorkspaceServices } from '../../../utils/useWorkspaceServices'
import NocFilterPanel from '../../common/NocFilterPanel.vue'
import NocTablePagination from '../../common/NocTablePagination.vue'
import NocSelect from '../../common/NocSelect.vue'
import WorkspaceServiceHistoryPanel from './WorkspaceServiceHistoryPanel.vue'
import WorkspaceServiceLogModal from './WorkspaceServiceLogModal.vue'
import WorkspaceMonitoredServicesCard from './WorkspaceMonitoredServicesCard.vue'
import WorkspaceServiceActionMenu from './WorkspaceServiceActionMenu.vue'
import WorkspaceIgnoreServiceModal from './WorkspaceIgnoreServiceModal.vue'
import WorkspacePurgeServiceModal from './WorkspacePurgeServiceModal.vue'

const { t } = useI18n()

const props = defineProps({
  serverId: { type: [Number, String], required: true },
  isOnline: { type: Boolean, default: true },
  isViewer: { type: Boolean, default: false },
  canManage: { type: Boolean, default: true },
  services: { type: Array, default: () => [] },
  monitoredServices: { type: Array, default: () => [] },
  availableLogs: { type: Array, default: () => [] },
})

const emit = defineEmits(['service-action', 'refresh', 'monitored-updated', 'open-logs-tab'])

const {
  search, statusFilter, bootFilter, currentPage, pageSize,
  showAddForm, adding, addForm, historyTarget, activeHistoryService, logTarget,
  ignoreTarget, purgeTarget, cleaning, staleServices,
  menuTarget, menuKind, runningCount, failedCount,
  filteredServices, paginatedServices, dropdownStyle,
  toggleSort, isUnitActive, isProtected, hasSystemdUnit, svcBadgeClass,
  openMenu, execSvc, openLogs, submitAddService,
  openIgnoreModal, openPurgeModal, unignoreService, deleteMonitoredService, cleanStale,
} = useWorkspaceServices({ props, emit })

const activeLogTarget = computed(() => {
  const t = logTarget.value
  if (!t) return null
  const key = String(t.unit || '').replace(/\.service$/, '').toLowerCase()
  const mon = (props.monitoredServices || []).find(s => String(s.service_name || '').replace(/\.service$/, '').toLowerCase() === key)
  if (mon) return { ...t, status: mon.status, port: mon.port ?? t.port, processName: mon.process_name ?? t.processName }
  const unit = (props.services || []).find(s => String(s.name || s.unit || '').replace(/\.service$/, '').toLowerCase() === key)
  if (unit) return { ...t, status: unit.sub || unit.status || unit.active || t.status, port: unit.port ?? t.port }
  return t
})
</script>
