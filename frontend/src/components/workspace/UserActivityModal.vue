<template>
  <NocModal
    :open="isOpen"
    :title="`User Activity: ${username}`"
    subtitle="Active sessions, login audit, sudo usage, and shell command history"
    size="2xl"
    z-index-class="z-[100020]"
    minimizable
    :minimized="isMinimized"
    @minimize="minimize"
    @close="$emit('close')"
  >
    <template #header-extra>
      <template v-if="!isViewer && isOnline">
        <NocButton
          v-for="s in (account?.sessions || []).filter(x => x.tty)"
          :key="s.tty"
          variant="danger"
          :title="`Terminate active session ${s.tty}`"
          @click="$emit('terminate-ssh', username, s.tty)"
        >
          Terminate {{ s.tty }}
        </NocButton>
      </template>
      <NocButton
        variant="secondary"
        :loading="loading"
        title="Refresh activity"
        @click="fetchActivity"
      >
        {{ loading ? 'Loading...' : 'Refresh' }}
      </NocButton>
      <NocButton
        variant="secondary"
        :disabled="filteredRows.length === 0"
        disabled-reason="No activity rows to export"
        title="Export visible activity to CSV"
        @click="exportCsv"
      >
        Export CSV
      </NocButton>
    </template>

    <template #subheader>
      <div v-if="account" class="grid grid-cols-2 lg:grid-cols-4 gap-2.5 px-4 py-3 border-b border-noc-border bg-noc-surface shrink-0">
        <div class="p-2.5 rounded-lg bg-noc-void border border-noc-border">
          <div class="text-[10px] uppercase text-noc-muted font-bold">UID / GID</div>
          <div class="text-sm font-bold text-noc-text mt-0.5">{{ account.uid ?? '-' }} / {{ account.gid ?? '-' }}</div>
          <div class="flex gap-2 mt-1">
            <NocBadge v-if="account.is_sudo" variant="info">Sudoer</NocBadge>
            <NocBadge :variant="account.is_system ? 'neutral' : 'ok'">{{ account.is_system ? 'System' : 'Regular' }}</NocBadge>
          </div>
        </div>
        <div class="p-2.5 rounded-lg bg-noc-void border border-noc-border">
          <div class="text-[10px] uppercase text-noc-muted font-bold">Primary &amp; Groups</div>
          <div class="text-xs font-bold text-noc-text mt-0.5 truncate">{{ account.group || '-' }}</div>
          <div class="text-[10px] text-noc-muted truncate mt-0.5" :title="(account.groups || []).join(', ')">
            {{ (account.groups || []).length ? account.groups.join(', ') : 'No secondary groups' }}
          </div>
        </div>
        <div class="p-2.5 rounded-lg bg-noc-void border border-noc-border">
          <div class="text-[10px] uppercase text-noc-muted font-bold">Home &amp; Shell</div>
          <div class="text-[11px] font-semibold text-noc-sub mt-0.5 truncate" :title="account.home">{{ account.home || '-' }}</div>
          <div class="text-[11px] text-noc-accent truncate mt-0.5">{{ account.shell || '-' }}</div>
        </div>
        <div class="p-2.5 rounded-lg bg-noc-void border border-noc-border">
          <div class="text-[10px] uppercase text-noc-muted font-bold">Sessions &amp; Last Login</div>
          <div class="text-xs font-bold mt-0.5" :class="(account.sessions || []).length ? 'text-[var(--status-ok-text)]' : 'text-noc-sub'">
            {{ (account.sessions || []).length }} Active
          </div>
          <div class="text-[10px] text-noc-muted truncate mt-0.5" :title="account.last_login">{{ account.last_login || 'No login history' }}</div>
        </div>
      </div>

      <div v-if="rows.length > 0" class="px-4 py-2 border-b border-noc-border bg-noc-surface flex items-center gap-1.5 flex-wrap shrink-0">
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
        <NocButton v-if="typeFilter" variant="secondary" class="ml-auto" @click="typeFilter = ''">
          Reset Filter
        </NocButton>
      </div>

      <div class="px-4 py-2 border-b border-noc-border bg-noc-surface flex items-center justify-between gap-3 flex-wrap shrink-0">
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
            class="bg-noc-void border border-noc-border rounded px-3 py-1 text-xs text-noc-text w-64 focus:border-noc-accent focus:outline-none"
          />
        </div>
        <span class="text-[11px] text-noc-muted">{{ filteredRows.length }} events</span>
      </div>
    </template>

    <div class="-m-4">
      <div v-if="errorMsg" class="m-4 p-3 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)]">{{ errorMsg }}</div>
      <div v-else-if="loading" class="py-12 text-center text-noc-muted">Loading user activity...</div>
      <table v-else class="w-full text-left border-collapse text-xs">
        <thead class="sticky top-0 bg-noc-card text-[10px] text-noc-muted border-b border-noc-border">
          <tr>
            <th class="px-3 py-2">{{ t('th_time') }}</th>
            <th class="px-3 py-2">{{ t('th_type') }}</th>
            <th class="px-3 py-2">{{ t('th_tty') }}</th>
            <th class="px-3 py-2">{{ t('th_source_ip') }}</th>
            <th class="px-3 py-2">{{ t('th_pwd') }}</th>
            <th class="px-3 py-2">{{ t('th_command_details') }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-noc-border/50">
          <tr v-if="paginatedRows.length === 0">
            <td colspan="6" class="px-4 py-10 text-center text-noc-muted">No user activity records found.</td>
          </tr>
          <tr v-for="(r, idx) in paginatedRows" :key="idx" class="hover:bg-noc-card-hover/40">
            <td class="px-3 py-1.5 text-noc-muted whitespace-nowrap">{{ r.ts || r.time || r.timestamp || '-' }}</td>
            <td class="px-3 py-1.5 whitespace-nowrap">
              <span class="px-1.5 py-0.5 rounded text-[10px] font-bold border" :class="typeBadgeClass(r.type)">
                {{ formatTypeLabel(r.type) }}
              </span>
            </td>
            <td class="px-3 py-1.5 text-noc-sub whitespace-nowrap">{{ r.tty || r.terminal || '-' }}</td>
            <td class="px-3 py-1.5 text-noc-sub whitespace-nowrap">{{ r.from || r.ip || r.source || '-' }}</td>
            <td class="px-3 py-1.5 text-noc-muted truncate max-w-[140px]" :title="r.pwd || ''">{{ r.pwd || '-' }}</td>
            <td class="px-3 py-1.5 text-noc-text break-all">{{ r.command || r.cmd || r.method || r.detail || r.message || '-' }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <template #footer>
      <div class="w-full">
        <NocTablePagination v-model:page="currentPage" v-model:pageSize="pageSize" :total="filteredRows.length" unitLabel="events" :pageSizeOptions="[10, 25, 50, 100, 'all']" />
      </div>
    </template>
  </NocModal>
</template>

<script setup>
import { useI18n } from '../../i18n'
import { useModalMinimize } from '../../utils/useModalMinimize'
import { useUserActivity } from '../../utils/useUserActivity'
import NocTablePagination from '../common/NocTablePagination.vue'
import NocSelect from '../common/NocSelect.vue'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'
import NocBadge from '../common/NocBadge.vue'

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
</script>
