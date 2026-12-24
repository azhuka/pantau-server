<template>
  <div class="space-y-4 font-mono">
    <!-- Card 1: Monitored Paths & Baselines -->
    <div class="noc-panel rounded-xl p-4 space-y-3">
      <div class="flex items-center justify-between border-b border-cyan-500/20 pb-2 flex-wrap gap-2">
        <div>
          <div class="flex items-center gap-2 flex-wrap">
            <h3 class="text-xs font-bold text-cyan-300 uppercase tracking-wider">File Integrity Monitoring (FIM)</h3>
            <span class="text-[11px] font-mono text-noc-sub">· {{ (fimPaths || []).length }} monitored</span>
            <span v-if="anomalyCount > 0" class="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-400">
              <span class="w-1.5 h-1.5 rounded-full bg-rose-400"></span>{{ anomalyCount }} changed
            </span>
            <span v-else class="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-400">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>Clean
            </span>
          </div>
          <p class="text-[11px] text-gray-400 mt-0.5">Tracks SHA-256 checksums, permissions, and ownership against saved baselines</p>
        </div>

        <div v-if="!isViewer" class="flex items-center gap-2 flex-wrap">
          <button type="button" :disabled="!isOnline" @click="showAddPath = !showAddPath" class="px-2.5 py-1 rounded bg-cyan-950 text-cyan-300 border border-cyan-600/50 hover:bg-cyan-900 transition cursor-pointer text-xs font-bold disabled:opacity-40 disabled:cursor-not-allowed" :title="isOnline ? 'Add file or directory to monitor' : 'Server offline: action disabled'">+ Add Path</button>
          <button type="button" :disabled="!isOnline" @click="emit('fim-action', { action: 'fim_scan', params: {} })" class="px-2.5 py-1 rounded bg-gray-900 text-gray-200 border border-gray-700 hover:border-cyan-500/50 hover:text-cyan-300 transition cursor-pointer text-xs font-bold inline-flex items-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed" :title="isOnline ? 'Verify monitored files now' : 'Server offline: action disabled'">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>
            <span>Scan Now</span>
          </button>
        </div>
      </div>

      <form v-if="showAddPath && !isViewer" @submit.prevent="submitAddPath" class="flex items-center gap-2 flex-wrap p-2.5 rounded-lg bg-noc-void border border-cyan-800/50 text-xs">
        <input v-model="newPathInput" type="text" required placeholder="/etc/nginx/nginx.conf" class="flex-1 min-w-[200px] px-2.5 py-1.5 rounded bg-gray-900 border border-gray-700 text-gray-100 outline-none focus:border-cyan-500" />
        <input v-model="newExcludesInput" type="text" placeholder="Excludes (optional: wp-content/cache, *.log, object-cache.php)" class="flex-1 min-w-[240px] px-2.5 py-1.5 rounded bg-gray-900 border border-gray-700 text-gray-100 outline-none focus:border-cyan-500" />
        <button type="submit" :disabled="!isOnline" :title="isOnline ? 'Add path to monitor' : 'Server offline: action disabled'" class="px-3 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed">Add</button>
        <button type="button" @click="showAddPath = false" class="px-2.5 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 cursor-pointer">Cancel</button>
      </form>

      <form v-if="editExcludesTarget && !isViewer" @submit.prevent="submitEditExcludes" class="flex items-center gap-2 flex-wrap p-2.5 rounded-lg bg-noc-void border border-amber-700/50 text-xs">
        <span class="text-amber-300 font-bold whitespace-nowrap">Excludes for {{ editExcludesTarget.path }}:</span>
        <input v-model="editExcludesInput" type="text" placeholder="wp-content/cache, wp-content/object-cache.php, *.log" class="flex-1 min-w-[260px] px-2.5 py-1.5 rounded bg-gray-900 border border-gray-700 text-gray-100 outline-none focus:border-amber-500" />
        <button type="submit" :disabled="!isOnline" :title="isOnline ? 'Save exclusions and update baseline' : 'Server offline: action disabled'" class="px-3 py-1.5 rounded bg-amber-700 hover:bg-amber-600 text-white font-bold cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed">Save &amp; Rebaseline</button>
        <button type="button" @click="editExcludesTarget = null" class="px-2.5 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 cursor-pointer">Cancel</button>
      </form>

      <div v-if="(fimPaths || []).length === 0" class="text-xs text-gray-400 py-6 text-center">No monitored paths reported yet.</div>
      <div v-else class="overflow-x-auto max-h-[360px]">
        <table class="w-full text-left text-xs border-collapse">
          <thead class="sticky top-0 bg-noc-surface z-10 border-b border-cyan-500/20 text-gray-400 font-bold tracking-wider">
            <tr>
              <th class="py-2 px-3">{{ t('fim_col_path') }}</th>
              <th class="py-2 px-3 text-center">{{ t('fim_col_category') }}</th>
              <th class="py-2 px-3 text-center">{{ t('fim_col_status') }}</th>
              <th class="py-2 px-3">{{ t('fim_col_size') }}</th>
              <th class="py-2 px-3">{{ t('fim_col_hash') }}</th>
              <th class="py-2 px-3">{{ t('fim_col_mtime') }}</th>
              <th class="py-2 px-3 text-center">{{ t('col_actions') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-800/40">
            <tr v-for="(fp, idx) in paginatedPaths" :key="`${fp.path}-${idx}`" class="hover:bg-cyan-950/20">
              <td class="py-2 px-3 font-semibold text-cyan-300 whitespace-nowrap">
                <div>{{ fp.path }}</div>
                <div v-if="fp.excludes && fp.excludes.length" class="text-[10px] font-normal text-gray-400 truncate max-w-[280px]" :title="`Excluded: ${fp.excludes.join(', ')}`">
                  Excludes: {{ fp.excludes.join(', ') }}
                </div>
              </td>
              <td class="py-2 px-3 text-center">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-bold" :class="fp.category === 'custom' ? 'bg-cyan-950 text-cyan-300 border border-cyan-800' : 'bg-gray-800 text-gray-400'">{{ fp.category === 'custom' ? 'Custom' : 'System' }}</span>
              </td>
              <td class="py-2 px-3 text-center">
                <span class="px-2 py-0.5 rounded text-[10px] font-bold border" :class="pathStatusClass(fp.status)">{{ fp.status || 'VALID' }}</span>
              </td>
              <td class="py-2 px-3 text-gray-300 whitespace-nowrap text-[11px]" :title="fp.size_detail || ''">{{ fp.size_human || '-' }}</td>
              <td class="py-2 px-3 text-gray-400 text-[11px] max-w-[180px] truncate">
                <button v-if="fp.sha256_hash && fp.sha256_hash !== '-'" type="button" @click="copyHash(fp.sha256_hash)" class="hover:text-cyan-300 cursor-pointer truncate max-w-full" :title="copiedHash === fp.sha256_hash ? 'Copied!' : `Click to copy: ${fp.sha256_hash}`">{{ fp.sha256_hash }}</button>
                <span v-else>-</span>
              </td>
              <td class="py-2 px-3 text-gray-400 text-[11px] whitespace-nowrap">{{ formatTs(fp.last_checked_at) }}</td>
              <td class="py-2 px-3 text-center">
                <button v-if="isViewer" type="button" :disabled="!fp.sha256_hash || fp.sha256_hash === '-'" @click="copyHash(fp.sha256_hash)" class="w-[26px] h-[26px] min-w-[26px] rounded bg-gray-900 border border-gray-700 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer disabled:opacity-40" title="Copy SHA-256 checksum" aria-label="Copy SHA-256 checksum">
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
                </button>
                <button v-else type="button" @click.stop="openMenu(fp, $event)" class="w-[26px] h-[26px] min-w-[26px] p-0 rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 hover:border-cyan-600/50 text-gray-300 hover:text-cyan-300 transition cursor-pointer inline-flex items-center justify-center" title="Path integrity actions" aria-label="Actions">
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <NocTablePagination v-model:page="pathsPage" v-model:pageSize="pathsPageSize" :total="(fimPaths || []).length" unitLabel="paths" :pageSizeOptions="[10, 25, 50, 'all']" />
    </div>

    <WorkspaceFimEventsCard
      :paginated-events="paginatedEvents"
      :filtered-events-total="filteredEvents.length"
      v-model:event-filter="eventFilter"
      :event-filters="eventFilters"
      :unack-count="unackCount"
      v-model:events-page="eventsPage"
      v-model:events-page-size="eventsPageSize"
      :is-online="isOnline"
      :is-viewer="isViewer"
      :format-ts="formatTs"
      @ack-all="emit('fim-ack-all')"
      @open-event-menu="openEventMenu"
    />

    <!-- Floating FIM Path Actions Dropdown -->
    <Teleport to="body">
      <div v-if="menuTarget" @click.stop :style="dropdownStyle" class="rounded-lg bg-noc-card border border-cyan-800/80 shadow-2xl z-[100005] py-1 font-mono text-xs divide-y divide-gray-800 select-none">
        <div class="py-0.5">
          <button type="button" :disabled="!isOnline" :title="isOnline ? 'Scan path integrity now' : 'Server offline: action disabled'" @click="execPathAction('fim_scan', menuTarget.path)" class="w-full px-3 py-1.5 text-left text-cyan-300 hover:bg-cyan-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Scan Now</button>
          <button v-if="menuTarget.sha256_hash && menuTarget.sha256_hash !== '-'" type="button" @click="copyHash(menuTarget.sha256_hash); menuTarget = null" class="w-full px-3 py-1.5 text-left text-gray-200 hover:bg-gray-800/80 cursor-pointer">Copy Checksum</button>
          <button type="button" :disabled="!isOnline" :title="isOnline ? 'Update baseline hash' : 'Server offline: action disabled'" @click="execPathAction('fim_rebaseline', menuTarget.path)" class="w-full px-3 py-1.5 text-left text-amber-300 hover:bg-amber-950/60 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Update Baseline</button>
          <button v-if="menuTarget.category === 'custom'" type="button" :disabled="!isOnline" :title="isOnline ? 'Exclude files or folders inside this path' : 'Server offline: action disabled'" @click="openEditExcludes(menuTarget)" class="w-full px-3 py-1.5 text-left text-gray-200 hover:bg-gray-800/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Configure Exclusions</button>
          <button v-if="menuTarget.category === 'custom'" type="button" :disabled="!isOnline" :title="isOnline ? 'Remove custom path' : 'Server offline: action disabled'" @click="execPathAction('fim_path_remove', menuTarget.path)" class="w-full px-3 py-1.5 text-left text-rose-400 hover:bg-rose-950/60 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Remove</button>
        </div>
      </div>
    </Teleport>

    <!-- Floating FIM Event Actions Dropdown -->
    <Teleport to="body">
      <div v-if="eventMenuTarget" @click.stop :style="eventDropdownStyle" class="rounded-lg bg-noc-card border border-cyan-800/80 shadow-2xl z-[100005] py-1 font-mono text-xs divide-y divide-gray-800 select-none">
        <div class="py-0.5">
          <button v-if="!eventMenuTarget.acknowledged" type="button" @click="emit('fim-ack', eventMenuTarget.id); eventMenuTarget = null" class="w-full px-3 py-1.5 text-left text-emerald-300 hover:bg-emerald-950/60 cursor-pointer">Acknowledge</button>
          <button v-else type="button" @click="emit('fim-unack', eventMenuTarget.id); eventMenuTarget = null" class="w-full px-3 py-1.5 text-left text-gray-300 hover:bg-gray-800/80 cursor-pointer">Unacknowledge</button>
          <button type="button" :disabled="!isOnline" :title="isOnline ? 'Scan path integrity now' : 'Server offline: action disabled'" @click="execEventAction('fim_scan', eventMenuTarget.path)" class="w-full px-3 py-1.5 text-left text-cyan-300 hover:bg-cyan-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Scan Now</button>
          <button type="button" :disabled="!isOnline" :title="isOnline ? 'Update baseline hash' : 'Server offline: action disabled'" @click="execEventAction('fim_rebaseline', eventMenuTarget.path)" class="w-full px-3 py-1.5 text-left text-amber-300 hover:bg-amber-950/60 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Update Baseline</button>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { useI18n } from '../../../i18n'
import { useWorkspaceFim } from '../../../utils/useWorkspaceFim'
import NocTablePagination from '../../common/NocTablePagination.vue'
import WorkspaceFimEventsCard from './WorkspaceFimEventsCard.vue'

const { t } = useI18n()

const props = defineProps({
  fimPaths: { type: Array, default: () => [] },
  fimEvents: { type: Array, default: () => [] },
  isOnline: { type: Boolean, default: true },
  isViewer: { type: Boolean, default: false },
})

const emit = defineEmits(['fim-action', 'fim-ack', 'fim-unack', 'fim-ack-all'])

const {
  showAddPath, newPathInput, newExcludesInput, editExcludesTarget, editExcludesInput,
  copiedHash, eventFilter, pathsPage, pathsPageSize,
  eventsPage, eventsPageSize, menuTarget, eventMenuTarget, eventFilters,
  anomalyCount, unackCount, paginatedPaths, filteredEvents, paginatedEvents,
  pathStatusClass, formatTs, dropdownStyle, openMenu, eventDropdownStyle, openEventMenu,
  execPathAction, execEventAction, submitAddPath, openEditExcludes, submitEditExcludes, copyHash,
} = useWorkspaceFim({ props, emit })
</script>
