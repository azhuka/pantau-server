<template>
  <div class="space-y-2.5 pt-2">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div>
        <h4 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">
          Action History
        </h4>
        <p class="text-[11px] text-gray-500">Audit trail of operator actions and commands executed from Pantau Server</p>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <span class="text-xs text-gray-400">{{ filteredActions.length }}<span v-if="hasActiveFilter"> / {{ actions.length }}</span> actions</span>
      </div>
    </div>

    <!-- Filter Bar -->
    <div v-if="actions.length > 0" class="flex flex-wrap items-center gap-2 bg-[#080d1a] border border-gray-800/80 rounded-lg p-2">
      <input
        v-model.trim="searchQuery"
        type="text"
        placeholder="Search operator, action, target, result..."
        class="flex-1 min-w-[180px] bg-[#050811] border border-gray-800 rounded px-2.5 py-1 text-xs text-gray-200 placeholder-gray-500 focus:outline-none focus:border-cyan-500/60"
      />
      <select v-model="filterUser" class="bg-[#050811] border border-gray-800 rounded px-2 py-1 text-xs text-gray-200 focus:outline-none focus:border-cyan-500/60">
        <option value="">All Operators</option>
        <option v-for="u in uniqueUsers" :key="u" :value="u">{{ u }}</option>
      </select>
      <select v-model="filterAction" class="bg-[#050811] border border-gray-800 rounded px-2 py-1 text-xs text-gray-200 focus:outline-none focus:border-cyan-500/60">
        <option value="">All Actions</option>
        <option v-for="a in uniqueActions" :key="a" :value="a">{{ a }}</option>
      </select>
      <select v-model="filterStatus" class="bg-[#050811] border border-gray-800 rounded px-2 py-1 text-xs text-gray-200 focus:outline-none focus:border-cyan-500/60">
        <option value="">All Statuses</option>
        <option v-for="s in uniqueStatuses" :key="s" :value="s">{{ s }}</option>
      </select>
      <button
        v-if="hasActiveFilter"
        type="button"
        @click="resetFilters"
        class="px-2 py-1 rounded text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-300 transition cursor-pointer"
      >
        Reset
      </button>
    </div>

    <div v-if="loading" class="bg-[#0b1220] border border-gray-800/80 rounded-xl p-6 text-center text-xs text-gray-400">
      Loading action history...
    </div>

    <div v-else-if="actions.length === 0" class="bg-[#0b1220] border border-gray-800/80 rounded-xl p-6 text-center text-xs text-gray-500">
      No action history recorded.
    </div>

    <div v-else-if="filteredActions.length === 0" class="bg-[#0b1220] border border-gray-800/80 rounded-xl p-6 text-center text-xs text-gray-500">
      No actions match the selected filters.
    </div>

    <div v-else class="bg-[#0b1220] border border-gray-800/80 rounded-xl overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="bg-[#080d1a] border-b border-gray-800 text-[11px] font-bold text-gray-400 uppercase tracking-wider">
              <th class="py-2.5 px-3 whitespace-nowrap">{{ t('dash_col_time') }}</th>
              <th class="py-2.5 px-3 whitespace-nowrap">{{ t('audit_col_operator') }}</th>
              <th class="py-2.5 px-3 whitespace-nowrap">{{ t('ws_col_action') }}</th>
              <th class="py-2.5 px-3">{{ t('audit_col_target') }}</th>
              <th class="py-2.5 px-3 text-center whitespace-nowrap">{{ t('col_status') }}</th>
              <th class="py-2.5 px-3">{{ t('audit_col_result') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-800/60">
            <tr v-for="act in pagedActions" :key="act.id" class="hover:bg-gray-800/30 transition-colors">
              <td class="py-2.5 px-3 text-gray-400 whitespace-nowrap" :title="`Execution Time: ${act.time || '-'}`">
                {{ formatIncidentTime(act.time) }}
              </td>
              <td class="py-2.5 px-3 font-semibold text-gray-200 whitespace-nowrap">
                {{ act.user || 'System' }}
              </td>
              <td class="py-2.5 px-3 whitespace-nowrap">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-bold bg-gray-800 text-cyan-300 border border-gray-700">
                  {{ act.action_label || act.action }}
                </span>
              </td>
              <td class="py-2.5 px-3 text-gray-200 font-medium max-w-[220px] truncate" :title="act.target || '-'">
                {{ act.target || '-' }}
              </td>
              <td class="py-2.5 px-3 text-center whitespace-nowrap">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase border" :class="statusBadgeClass(act.status)">
                  {{ (act.status || 'INFO').toUpperCase() }}
                </span>
              </td>
              <td class="py-2.5 px-3 text-gray-400 max-w-xs truncate" :title="act.result || '-'">
                {{ act.result || '-' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <NocTablePagination
        v-model:page="currentPage"
        v-model:pageSize="pageSize"
        :total="filteredActions.length"
        unitLabel="actions"
        :pageSizeOptions="[10, 25, 50, 100, 'all']"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useI18n } from '../../../i18n'
import { formatIncidentTime } from '../../../utils/formatters'
import NocTablePagination from '../../common/NocTablePagination.vue'

const { t } = useI18n()

const props = defineProps({
  serverId: { type: Number, required: true },
  refreshKey: { type: Number, default: 0 },
})

const actions = ref([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const searchQuery = ref('')
const filterUser = ref('')
const filterAction = ref('')
const filterStatus = ref('')

const uniqueUsers = computed(() => [...new Set(actions.value.map((a) => a.user || 'System'))].sort())
const uniqueActions = computed(() => [...new Set(actions.value.map((a) => a.action_label || a.action || '-'))].sort())
const uniqueStatuses = computed(() => [...new Set(actions.value.map((a) => (a.status || 'INFO').toUpperCase()))].sort())
const hasActiveFilter = computed(() => !!(searchQuery.value || filterUser.value || filterAction.value || filterStatus.value))

const filteredActions = computed(() => {
  const q = searchQuery.value.toLowerCase()
  return actions.value.filter((a) => {
    const user = a.user || 'System'
    const act = a.action_label || a.action || '-'
    const st = (a.status || 'INFO').toUpperCase()
    if (filterUser.value && user !== filterUser.value) return false
    if (filterAction.value && act !== filterAction.value) return false
    if (filterStatus.value && st !== filterStatus.value) return false
    if (q) {
      const hay = `${user} ${act} ${a.target || ''} ${a.result || ''} ${st}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
})

const pagedActions = computed(() => {
  if (pageSize.value === 'all') return filteredActions.value
  const start = (currentPage.value - 1) * pageSize.value
  return filteredActions.value.slice(start, start + pageSize.value)
})

function resetFilters() {
  searchQuery.value = ''
  filterUser.value = ''
  filterAction.value = ''
  filterStatus.value = ''
}

watch([searchQuery, filterUser, filterAction, filterStatus], () => {
  currentPage.value = 1
})

function statusBadgeClass(st) {
  const s = (st || '').toUpperCase()
  if (['SUCCESS', 'EXECUTED', 'RESOLVED', 'OK'].includes(s)) return 'bg-emerald-950/70 text-emerald-300 border-emerald-700/60'
  if (['FAILED', 'ERROR', 'DETECTED'].includes(s)) return 'bg-rose-950/70 text-rose-300 border-rose-700/60'
  if (['PENDING', 'EXECUTING', 'QUEUED'].includes(s)) return 'bg-amber-950/70 text-amber-300 border-amber-700/60'
  return 'bg-gray-800 text-gray-300 border-gray-700'
}

async function fetchActions() {
  if (!props.serverId) return
  loading.value = actions.value.length === 0
  try {
    const token = localStorage.getItem('pantau_token')
    const res = await fetch(`/api/servers/${props.serverId}/actions?limit=100`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    const data = await res.json()
    if (data.ok) actions.value = data.actions || []
  } catch (e) {
    // keep existing list on transient error
  } finally {
    loading.value = false
  }
}

watch(() => [props.serverId, props.refreshKey], () => {
  currentPage.value = 1
  fetchActions()
})

onMounted(fetchActions)
</script>
