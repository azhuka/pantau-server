<template>
  <div class="noc-panel rounded-xl p-4 font-mono space-y-3">

    <div class="flex items-center justify-between border-b border-cyan-500/20 pb-2 flex-wrap gap-2">
      <div class="flex items-center gap-2 flex-wrap">
        <h3 class="text-xs font-bold text-cyan-300 uppercase tracking-wider">Packages</h3>
        <button
          type="button"
          @click="statusFilter = 'all'"
          class="px-2 py-0.5 rounded text-[11px] bg-cyan-950/70 border border-cyan-800/60 text-cyan-300 hover:border-cyan-400 cursor-pointer"
          title="Show all installed packages"
        >
          {{ (packagesList || []).length }} installed
        </button>
        <button
          v-if="upgradableTotal > 0"
          type="button"
          @click="statusFilter = statusFilter === 'upgradable' ? 'all' : 'upgradable'"
          class="px-2 py-0.5 rounded text-[11px] font-bold border transition cursor-pointer"
          :class="statusFilter === 'upgradable' ? 'bg-amber-950 text-amber-200 border-amber-400' : 'bg-amber-950/40 text-amber-300 border-amber-800/50 hover:border-amber-500'"
          title="Filter upgradable packages (click again to reset)"
        >
          {{ upgradableTotal }} upgradable
        </button>
      </div>

      <div class="flex items-center gap-1.5">
        <button
          type="button"
          :disabled="!isOnline || refreshing"
          @click="$emit('refresh-packages')"
          class="w-[26px] h-[26px] rounded border transition inline-flex items-center justify-center"
          :class="!isOnline || refreshing ? 'border-gray-800 bg-gray-900/40 text-gray-500 opacity-40 cursor-not-allowed' : 'border-gray-700 bg-gray-900 text-gray-300 hover:bg-cyan-950 hover:text-cyan-300 hover:border-cyan-600/50 cursor-pointer'"
          :title="!isOnline ? 'Host is offline' : (refreshing ? 'Refreshing package inventory...' : 'Refresh packages list from host')"
         :aria-label="!isOnline ? 'Host is offline' : (refreshing ? 'Refreshing package inventory...' : 'Refresh packages list from host')">
          <svg class="w-3.5 h-3.5" :class="{ 'animate-spin': refreshing }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
        </button>
        <button
          v-if="canApt && !isViewer"
          type="button"
          :disabled="!isOnline || upgradableTotal <= 0 || aptTaskRunning"
          @click="$emit('upgrade-all')"
          class="w-[26px] h-[26px] rounded border transition inline-flex items-center justify-center"
          :class="(!isOnline || upgradableTotal <= 0 || aptTaskRunning) ? 'border-gray-800 bg-gray-900/40 text-gray-500 opacity-40 cursor-not-allowed' : 'border-amber-700/60 bg-amber-950/50 text-amber-300 hover:bg-amber-900/70 hover:text-white cursor-pointer'"
          :title="!isOnline ? 'Host is offline' : (aptTaskRunning ? 'Another APT task is currently running' : (upgradableTotal <= 0 ? 'All packages are up-to-date' : `Upgrade all ${upgradableTotal} upgradable packages`))"
         :aria-label="!isOnline ? 'Host is offline' : (aptTaskRunning ? 'Another APT task is currently running' : (upgradableTotal <= 0 ? 'All packages are up-to-date' : `Upgrade all ${upgradableTotal} upgradable packages`))">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="16 12 12 8 8 12"/><line x1="12" y1="16" x2="12" y2="8"/></svg>
        </button>
      </div>
    </div>

    <NocFilterPanel
      :has-active-filters="Boolean(typeFilter !== 'all' || statusFilter !== 'all' || search.trim())"
      :summary-text="`${filteredPackages.length} of ${(packagesList || []).length} packages`"
      compact
      @reset="typeFilter = 'all'; statusFilter = 'all'; search = ''"
    >
      <template #fields>
        <div class="noc-filter-col-search">
          <label class="noc-filter-label" for="pkg-search-input">{{ t('flt_search') }}</label>
          <div class="noc-filter-search-box">
            <svg class="w-3.5 h-3.5 text-gray-500 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input id="pkg-search-input" v-model="search" type="search" placeholder="Search package, version, arch, description..." />
          </div>
        </div>
        <div class="noc-filter-col">
          <label class="noc-filter-label">{{ t('flt_pkg_type') }}</label>
          <NocSelect
            v-model="typeFilter"
            class="min-w-[125px]"
            :aria-label="t('flt_pkg_type')"
            :options="[
              { value: 'all', label: t('flt_pkg_all_types') },
              { value: 'user', label: t('flt_pkg_user') },
              { value: 'system', label: t('flt_pkg_system') },
            ]"
          />
        </div>
        <div class="noc-filter-col">
          <label class="noc-filter-label">{{ t('flt_status') }}</label>
          <NocSelect
            v-model="statusFilter"
            class="min-w-[155px]"
            :aria-label="t('flt_status')"
            :options="[
              { value: 'all', label: t('flt_all_statuses') },
              { value: 'upgradable', label: 'Upgradable Available' },
              { value: 'running', label: 'running' },
              { value: 'exited', label: 'exited (active)' },
              { value: 'failed', label: 'failed' },
              { value: 'inactive', label: 'inactive' },
              { value: 'installed', label: 'installed' },
            ]"
          />
        </div>
      </template>
    </NocFilterPanel>

    <div v-if="paginatedPackages.length === 0" class="text-xs text-gray-400 py-8 text-center">
      {{ (packagesList || []).length === 0 ? 'No package list cached. Click Refresh to scan.' : 'No packages match the selected criteria.' }}
    </div>
    <div v-else class="overflow-x-auto max-h-[380px]">
      <table class="w-full text-left text-xs border-collapse">
        <thead class="sticky top-0 bg-noc-surface z-10 border-b border-cyan-500/20 text-gray-400 font-bold">
          <tr>
            <th class="py-2 px-3 cursor-pointer select-none whitespace-nowrap" @click="toggleSort('status')">{{ t('col_pkg_status') }} <span class="text-[10px] opacity-70">{{ sortIcon('status') }}</span></th>
            <th class="py-2 px-3 cursor-pointer select-none whitespace-nowrap" @click="toggleSort('name')">{{ t('col_pkg_name') }} <span class="text-[10px] opacity-70">{{ sortIcon('name') }}</span></th>
            <th class="py-2 px-3 text-center cursor-pointer select-none whitespace-nowrap" @click="toggleSort('is_user')">{{ t('col_pkg_type') }} <span class="text-[10px] opacity-70">{{ sortIcon('is_user') }}</span></th>
            <th class="py-2 px-3 cursor-pointer select-none whitespace-nowrap" @click="toggleSort('current_version')">{{ t('col_pkg_version') }} <span class="text-[10px] opacity-70">{{ sortIcon('current_version') }}</span></th>
            <th class="py-2 px-3 text-right cursor-pointer select-none whitespace-nowrap" @click="toggleSort('size_kb')">{{ t('col_pkg_size') }} <span class="text-[10px] opacity-70">{{ sortIcon('size_kb') }}</span></th>
            <th class="py-2 px-3">{{ t('ws_col_description') }}</th>
            <th class="py-2 px-3 text-center w-24">{{ t('col_actions') }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/40">
          <tr v-for="(pkg, idx) in paginatedPackages" :key="pkg.name + idx" class="hover:bg-cyan-950/20">
            <td class="py-2 px-3 whitespace-nowrap">
              <span class="px-1.5 py-0.5 rounded text-[10px] font-bold border" :class="statusBadgeClass(pkg.status)">{{ pkg.status || 'installed' }}</span>
            </td>
            <td class="py-2 px-3 font-semibold text-gray-200 whitespace-nowrap">
              <span>{{ pkg.name }}</span>
              <span v-if="pkg.arch" class="ml-1.5 text-[10px] px-1 rounded bg-gray-900 text-gray-400 border border-gray-700/70">{{ pkg.arch }}</span>
            </td>
            <td class="py-2 px-3 text-center whitespace-nowrap">
              <span class="px-1.5 py-0.5 rounded text-[10px] border" :class="pkg.is_user ? 'bg-cyan-950 text-cyan-300 border-cyan-800/60' : 'bg-gray-900 text-gray-400 border-gray-800'">
                {{ pkg.is_user ? 'App' : 'System' }}
              </span>
            </td>
            <td class="py-2 px-3 whitespace-nowrap text-gray-300">
              <span>{{ pkg.current_version || pkg.version || '-' }}</span>
              <span v-if="isUpgradable(pkg)" class="ml-1.5 px-1.5 py-0.5 rounded text-[10px] font-bold bg-amber-950/70 text-amber-300 border border-amber-700/60" :title="`Update available: ${pkg.candidate_version || pkg.new_version}`">
                ↑ {{ pkg.candidate_version || pkg.new_version || 'update' }}
              </span>
            </td>
            <td class="py-2 px-3 text-right text-gray-400 whitespace-nowrap">{{ formatSize(pkg.size_kb) }}</td>
            <td class="py-2 px-3 text-gray-400 truncate max-w-xs" :title="pkg.summary || ''">{{ pkg.summary || '-' }}</td>
            <td class="py-2 px-3 text-center whitespace-nowrap">
              <button
                v-if="!canApt || isViewer"
                type="button"
                @click="$emit('view-logs', pkg.name)"
                class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 hover:border-cyan-600/50 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer"
                :title="`View dpkg/apt logs for ${pkg.name}`"
               :aria-label="`View dpkg/apt logs for ${pkg.name}`">
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
              </button>
              <button
                v-else
                type="button"
                @click.stop="openMenu(pkg, $event)"
                class="w-[26px] h-[26px] min-w-[26px] p-0 rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 hover:border-cyan-600/50 text-gray-300 hover:text-cyan-300 transition cursor-pointer inline-flex items-center justify-center"
                :title="`Actions for ${pkg.name}`"
                aria-label="Actions"
              >
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <NocTablePagination v-model:page="currentPage" v-model:pageSize="pageSize" :total="sortedPackages.length" unitLabel="packages" :pageSizeOptions="[10, 25, 50, 100, 'all']" />

    <Teleport to="body">
      <div v-if="menuTarget" @click.stop :style="dropdownStyle" class="rounded-lg bg-noc-card border border-cyan-800/80 shadow-lg z-[100005] py-1 font-mono text-xs divide-y divide-gray-800 select-none">
        <div class="py-0.5">
          <button
            type="button"
            :disabled="!isOnline || !isUpgradable(menuTarget) || aptTaskRunning"
            @click="act('upgrade-package', menuTarget.name)"
            class="w-full px-3 py-1.5 text-left text-amber-300 hover:bg-amber-950/60 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
            :title="!isOnline ? 'Host is offline' : (!isUpgradable(menuTarget) ? 'Package is already up-to-date' : (aptTaskRunning ? 'Another APT task is running' : `Upgrade ${menuTarget.name}`))"
          >
            {{ isUpgradable(menuTarget) ? 'Upgrade Package' : 'Up-to-date' }}
          </button>
          <button
            type="button"
            :disabled="!isOnline"
            @click="act('view-logs', menuTarget.name)"
            class="w-full px-3 py-1.5 text-left text-cyan-300 hover:bg-cyan-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
            :title="isOnline ? `View dpkg/apt logs for ${menuTarget.name}` : 'Host is offline'"
          >
            View Logs
          </button>
          <button
            type="button"
            :disabled="!isOnline"
            @click="act('clear-cache', menuTarget.name)"
            class="w-full px-3 py-1.5 text-left text-gray-300 hover:bg-gray-800/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
            :title="isOnline ? `Clear apt archive cache for ${menuTarget.name}` : 'Host is offline'"
          >
            Clear Cache
          </button>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { useI18n } from '../../../i18n'
import { useWorkspacePackages } from '../../../utils/useWorkspacePackages'
import NocFilterPanel from '../../common/NocFilterPanel.vue'
import NocTablePagination from '../../common/NocTablePagination.vue'
import NocSelect from '../../common/NocSelect.vue'

const { t } = useI18n()

const props = defineProps({
  server: { type: Object, default: () => ({}) },
  packagesList: { type: Array, default: () => [] },
  canApt: { type: Boolean, default: false },
  isViewer: { type: Boolean, default: false },
  isOnline: { type: Boolean, default: true },
  aptTaskRunning: { type: Boolean, default: false },
  refreshing: { type: Boolean, default: false },
})

const emit = defineEmits(['upgrade-package', 'upgrade-all', 'refresh-packages', 'clear-cache', 'view-logs'])

const {
  search, typeFilter, statusFilter, currentPage, pageSize, menuTarget,
  isUpgradable, upgradableTotal, filteredPackages, sortedPackages, paginatedPackages,
  toggleSort, sortIcon, statusBadgeClass, formatSize, dropdownStyle, openMenu, act,
} = useWorkspacePackages({ props, emit })
</script>
