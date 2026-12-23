<template>
  <Teleport to="body">
    <div
      v-if="isOpen"
      v-show="!isMinimized"
      class="fixed inset-0 z-[100020] bg-black/80 flex items-center justify-center p-4 text-xs"
    >
      <div class="bg-noc-card border border-cyan-500/40 rounded-xl w-full max-w-5xl max-h-[88vh] flex flex-col shadow-lg overflow-hidden">
        <!-- Header -->
        <div class="px-5 py-3 border-b border-gray-800 bg-noc-surface flex items-center justify-between flex-wrap gap-2 shrink-0">
          <div>
            <h3 class="text-sm font-bold text-cyan-300">User Activity: {{ username }}</h3>
            <p class="text-[11px] text-gray-400">Active sessions, login audit, sudo usage, and shell command history</p>
          </div>
          <div class="flex items-center gap-2 flex-wrap">
            <template v-if="!isViewer && isOnline">
              <button
                v-for="s in (account?.sessions || []).filter(x => x.tty)"
                :key="s.tty"
                type="button"
                @click="$emit('terminate-ssh', username, s.tty)"
                class="px-2.5 py-1 rounded border border-rose-700 bg-rose-950/70 text-rose-300 hover:bg-rose-800 hover:text-white font-bold cursor-pointer transition"
                :title="`Terminate active session ${s.tty}`"
              >
                Terminate {{ s.tty }}
              </button>
            </template>
            <button
              type="button"
              @click="fetchActivity"
              :disabled="loading"
              :title="loading ? 'Loading activity...' : 'Refresh activity'"
              class="px-2.5 py-1 rounded border border-gray-700 bg-gray-900 text-gray-300 hover:text-white cursor-pointer disabled:opacity-40"
            >
              {{ loading ? 'Loading...' : 'Refresh' }}
            </button>
            <button
              type="button"
              @click="exportCsv"
              :disabled="filteredRows.length === 0"
              :title="filteredRows.length === 0 ? 'No activity rows to export' : 'Export visible activity to CSV'"
              class="px-2.5 py-1 rounded border border-gray-700 bg-gray-900 text-gray-300 hover:text-white cursor-pointer disabled:opacity-40"
            >
              Export CSV
            </button>
            <button type="button" @click="minimize" class="p-1 text-gray-400 hover:text-cyan-300 cursor-pointer" title="Minimize" aria-label="Minimize">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                <line x1="5" y1="12" x2="19" y2="12"/>
              </svg>
            </button>
            <button type="button" @click="$emit('close')" class="p-1 text-gray-400 hover:text-white cursor-pointer" title="Close" aria-label="Close">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
              </svg>
            </button>
          </div>
        </div>

        <!-- 4 Account Summary Cards -->
        <div v-if="account" class="grid grid-cols-2 lg:grid-cols-4 gap-2.5 px-5 py-3 border-b border-gray-800/80 bg-noc-surface shrink-0">
          <div class="p-2.5 rounded-lg bg-noc-void border border-gray-800/80">
            <div class="text-[10px] uppercase text-gray-400 font-bold">UID / GID</div>
            <div class="text-sm font-bold text-gray-100 mt-0.5">{{ account.uid ?? '-' }} / {{ account.gid ?? '-' }}</div>
            <div class="flex gap-1 mt-1">
              <span v-if="account.is_sudo" class="px-1.5 py-0.2 rounded text-[9px] font-bold bg-cyan-950 text-cyan-300 border border-cyan-800">Sudoer</span>
              <span class="px-1.5 py-0.2 rounded text-[9px] font-bold" :class="account.is_system ? 'bg-gray-800 text-gray-400' : 'bg-emerald-950 text-emerald-300'">{{ account.is_system ? 'System' : 'Regular' }}</span>
            </div>
          </div>
          <div class="p-2.5 rounded-lg bg-noc-void border border-gray-800/80">
            <div class="text-[10px] uppercase text-gray-400 font-bold">Primary &amp; Groups</div>
            <div class="text-xs font-bold text-gray-100 mt-0.5 truncate">{{ account.group || '-' }}</div>
            <div class="text-[10px] text-gray-400 truncate mt-0.5" :title="(account.groups || []).join(', ')">
              {{ (account.groups || []).length ? account.groups.join(', ') : 'No secondary groups' }}
            </div>
          </div>
          <div class="p-2.5 rounded-lg bg-noc-void border border-gray-800/80">
            <div class="text-[10px] uppercase text-gray-400 font-bold">Home &amp; Shell</div>
            <div class="text-[11px] font-semibold text-gray-200 mt-0.5 truncate" :title="account.home">{{ account.home || '-' }}</div>
            <div class="text-[11px] text-cyan-400 truncate mt-0.5">{{ account.shell || '-' }}</div>
          </div>
          <div class="p-2.5 rounded-lg bg-noc-void border border-gray-800/80">
            <div class="text-[10px] uppercase text-gray-400 font-bold">Sessions &amp; Last Login</div>
            <div class="text-xs font-bold mt-0.5" :class="(account.sessions || []).length ? 'text-emerald-400' : 'text-gray-300'">
              {{ (account.sessions || []).length }} Active
            </div>
            <div class="text-[10px] text-gray-400 truncate mt-0.5" :title="account.last_login">{{ account.last_login || 'No login history' }}</div>
          </div>
        </div>

        <!-- Interactive Category Chips -->
        <div v-if="rows.length > 0" class="px-5 py-2 border-b border-gray-800/80 bg-noc-surface flex items-center gap-1.5 flex-wrap shrink-0">
          <button
            v-for="chip in categoryChips"
            :key="chip.id"
            type="button"
            @click="typeFilter = typeFilter === chip.id ? '' : chip.id"
            class="px-2 py-0.5 rounded text-[10px] font-bold border transition cursor-pointer"
            :class="typeFilter === chip.id ? 'ring-1 ring-cyan-400 ' + chip.cls : chip.cls + ' opacity-85 hover:opacity-100'"
          >
            {{ chip.label }}: {{ chip.count }}
          </button>
          <button v-if="typeFilter" type="button" @click="typeFilter = ''" class="ml-auto px-2 py-0.5 rounded text-[10px] text-gray-300 hover:text-white bg-gray-800 cursor-pointer">
            Reset Filter
          </button>
        </div>

        <!-- Search & Type Filter Bar -->
        <div class="px-5 py-2 border-b border-gray-800 bg-noc-surface flex items-center justify-between gap-3 flex-wrap shrink-0">
          <div class="flex items-center gap-2 flex-wrap">
            <NocSelect
              v-model="typeFilter"
              class="w-44"
              full-width
              aria-label="Event Type Filter"
              :options="[
                { value: '', label: 'All Event Types' },
                { value: 'aktif', label: 'Active Session' },
                { value: 'login', label: 'Login' },
                { value: 'selesai', label: 'Logout / Completed' },
                { value: 'shell', label: 'Shell Command' },
                { value: 'sudo', label: 'Sudo Execution' },
                { value: 'proses', label: 'Active Process' },
                { value: 'cron', label: 'Cron Task' },
                { value: 'sistem', label: 'System Journal' },
                { value: 'gagal', label: 'Failed Login' },
                { value: 'sudo_gagal', label: 'Failed Sudo' },
              ]"
            />
            <input
              v-model="search"
              type="search"
              placeholder="Filter command, IP, PWD, TTY..."
              class="bg-noc-void border border-gray-700 rounded px-3 py-1 text-xs text-gray-200 w-64 focus:border-cyan-500 focus:outline-none"
            />
          </div>
          <span class="text-[11px] text-gray-400">{{ filteredRows.length }} events</span>
        </div>

        <!-- Table -->
        <div class="flex-1 overflow-y-auto">
          <div v-if="errorMsg" class="m-4 p-3 rounded bg-rose-950/60 border border-rose-700/60 text-rose-200">{{ errorMsg }}</div>
          <div v-else-if="loading" class="py-12 text-center text-gray-400">Loading user activity...</div>
          <table v-else class="w-full text-left border-collapse">
            <thead class="sticky top-0 bg-noc-card text-[10px] text-gray-400 border-b border-gray-800">
              <tr>
                <th class="px-3 py-2">{{ t('th_time') }}</th>
                <th class="px-3 py-2">{{ t('th_type') }}</th>
                <th class="px-3 py-2">{{ t('th_tty') }}</th>
                <th class="px-3 py-2">{{ t('th_source_ip') }}</th>
                <th class="px-3 py-2">{{ t('th_pwd') }}</th>
                <th class="px-3 py-2">{{ t('th_command_details') }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-800/50">
              <tr v-if="paginatedRows.length === 0">
                <td colspan="6" class="px-4 py-10 text-center text-gray-500">No user activity records found.</td>
              </tr>
              <tr v-for="(r, idx) in paginatedRows" :key="idx" class="hover:bg-cyan-950/15">
                <td class="px-3 py-1.5 text-gray-400 whitespace-nowrap">{{ r.ts || r.time || r.timestamp || '-' }}</td>
                <td class="px-3 py-1.5 whitespace-nowrap">
                  <span class="px-1.5 py-0.5 rounded text-[10px] font-bold border" :class="typeBadgeClass(r.type)">
                    {{ formatTypeLabel(r.type) }}
                  </span>
                </td>
                <td class="px-3 py-1.5 text-gray-300 whitespace-nowrap">{{ r.tty || r.terminal || '-' }}</td>
                <td class="px-3 py-1.5 text-gray-300 whitespace-nowrap">{{ r.from || r.ip || r.source || '-' }}</td>
                <td class="px-3 py-1.5 text-gray-400 truncate max-w-[140px]" :title="r.pwd || ''">{{ r.pwd || '-' }}</td>
                <td class="px-3 py-1.5 text-gray-200 break-all">{{ r.command || r.cmd || r.method || r.detail || r.message || '-' }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="px-4 py-2 border-t border-gray-800 bg-noc-surface shrink-0">
          <NocTablePagination v-model:page="currentPage" v-model:pageSize="pageSize" :total="filteredRows.length" unitLabel="events" :pageSizeOptions="[10, 25, 50, 100, 'all']" />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { useI18n } from '../../i18n'
import { useModalEsc } from '../../utils/useModalEsc'
import { useModalMinimize } from '../../utils/useModalMinimize'
import { useUserActivity } from '../../utils/useUserActivity'
import NocTablePagination from '../common/NocTablePagination.vue'
import NocSelect from '../common/NocSelect.vue'

const { t } = useI18n()

const props = defineProps({
  isOpen: Boolean,
  serverId: Number,
  username: { type: String, default: '' },
  account: { type: Object, default: null },
  isOnline: { type: Boolean, default: true },
  isViewer: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'terminate-ssh'])

const {
  loading, errorMsg, rows, search, typeFilter, currentPage, pageSize,
  categoryChips, filteredRows, paginatedRows,
  formatTypeLabel, typeBadgeClass, fetchActivity, exportCsv,
} = useUserActivity(props)

const { isMinimized, minimize } = useModalMinimize({
  id: 'user-activity',
  isOpen: () => props.isOpen,
  title: () => `User Activity: ${props.username || 'User'}`,
  subtitle: () => (props.account?.group ? `Group: ${props.account.group}` : 'Sessions & Audit'),
  onClose: () => emit('close'),
})

useModalEsc(() => props.isOpen && !isMinimized.value, () => emit('close'))
</script>
