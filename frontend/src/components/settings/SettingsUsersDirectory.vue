<template>
  <div class="p-4 rounded-xl bg-noc-surface border border-cyan-900/40 relative space-y-4 font-mono">
    <div class="flex items-center justify-between flex-wrap gap-3">
      <div>
        <h3 class="text-xs font-bold text-gray-200 uppercase tracking-widest flex items-center gap-2">
          <span>{{ t('settings_users_title') }}</span>
        </h3>
        <p class="text-xs text-gray-400 mt-0.5">{{ t('settings_dir_desc') }}</p>
      </div>

      <div class="flex items-center gap-2">
        <span class="text-xs px-2 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-800">{{ users.length }} accounts</span>
        <button
          v-if="profile?.is_master_admin || profile?.permissions?.can_manage_users || profile?.permissions?.can_manage_viewers"
          @click="$emit('add-user')"
          class="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold transition cursor-pointer flex items-center gap-1.5 shadow-sm"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          <span>{{ t('settings_add_user_btn') || 'Add User' }}</span>
        </button>
      </div>
    </div>

    <div :class="profile?.is_master_admin ? 'grid grid-cols-2 sm:grid-cols-4 gap-2' : 'grid grid-cols-1 sm:grid-cols-3 gap-2'">
      <div class="p-2.5 rounded bg-noc-card border border-gray-800 text-center">
        <div class="text-[10px] text-gray-400 uppercase font-semibold">{{ t('settings_kpi_total') }}</div>
        <div class="text-base font-extrabold text-gray-100 mt-0.5">{{ users.length }}</div>
      </div>
      <div v-if="profile?.is_master_admin" class="p-2.5 rounded bg-noc-card border border-gray-800 text-center">
        <div class="text-[10px] text-cyan-400 uppercase font-semibold">{{ t('settings_kpi_master') }}</div>
        <div class="text-base font-extrabold text-cyan-300 mt-0.5">{{ users.filter(u => u.role === 'master_admin').length }}</div>
      </div>
      <div class="p-2.5 rounded bg-noc-card border border-gray-800 text-center">
        <div class="text-[10px] text-emerald-400 uppercase font-semibold">{{ t('settings_kpi_operator') }}</div>
        <div class="text-base font-extrabold text-emerald-300 mt-0.5">{{ users.filter(u => u.role === 'operator').length }}</div>
      </div>
      <div class="p-2.5 rounded bg-noc-card border border-gray-800 text-center">
        <div class="text-[10px] text-amber-400 uppercase font-semibold">{{ t('settings_kpi_viewer') }}</div>
        <div class="text-base font-extrabold text-amber-300 mt-0.5">{{ users.filter(u => u.role === 'viewer').length }}</div>
      </div>
    </div>

    <div class="flex items-center justify-between flex-wrap gap-2.5 pt-2 border-t border-gray-800/80 text-xs">
      <div class="flex items-center gap-2 flex-wrap flex-1">
        <div class="flex items-center gap-1.5">
          <span class="text-gray-400 text-[11px]">{{ t('settings_filter_role') }}</span>
          <NocSelect
            :model-value="roleFilter"
            @update:model-value="$emit('update:roleFilter', $event)"
            class="min-w-[125px]"
            full-width
            :aria-label="t('settings_filter_role')"
            :options="roleFilterOptions"
          />
        </div>
        <div class="flex items-center gap-1.5">
          <span class="text-gray-400 text-[11px]">{{ t('settings_filter_status') }}</span>
          <NocSelect
            :model-value="statusFilter"
            @update:model-value="$emit('update:statusFilter', $event)"
            class="min-w-[115px]"
            full-width
            :aria-label="t('settings_filter_status')"
            :options="[
              { value: '', label: t('settings_all_status') },
              { value: 'active', label: t('settings_status_active') },
              { value: 'disabled', label: t('settings_status_disabled') },
            ]"
          />
        </div>
      </div>

      <div class="flex items-center gap-2 flex-wrap w-full sm:w-auto">
        <div class="w-full sm:w-56">
          <input :value="searchQuery" @input="$emit('update:searchQuery', $event.target.value)" type="search" :placeholder="t('settings_search_placeholder')" class="w-full bg-noc-card border border-gray-800 rounded px-3 py-1 text-xs text-gray-200 focus:border-cyan-500 outline-none" />
        </div>
        <button v-if="roleFilter || statusFilter || searchQuery.trim()" type="button" @click="$emit('reset-filters')" class="px-2.5 py-1 rounded bg-gray-900 border border-amber-700/50 text-amber-300 hover:border-amber-400 text-xs font-mono font-bold transition cursor-pointer">{{ t('flt_reset') }}</button>
        <span class="text-[11px] font-mono text-gray-400 whitespace-nowrap">{{ filteredUsers.length }} of {{ users.length }} users</span>
      </div>
    </div>

    <div class="overflow-x-auto border border-gray-800/80 rounded-lg">
      <table class="w-full text-left border-collapse text-xs">
        <thead>
          <tr class="bg-noc-card border-b border-gray-800 text-[11px] text-gray-400 font-bold tracking-wider">
            <th class="py-2.5 px-3 w-10 text-center">{{ t('settings_col_num') }}</th>
            <th class="py-2.5 px-3">{{ t('settings_col_username') }}</th>
            <th class="py-2.5 px-3">{{ t('settings_col_role') }}</th>
            <th class="py-2.5 px-3">{{ t('settings_col_status') }}</th>
            <th class="py-2.5 px-3">{{ t('settings_col_last_login') }}</th>
            <th class="py-2.5 px-3 text-right">{{ t('settings_col_actions') }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/60">
          <tr v-for="(u, idx) in filteredUsers" :key="u.id" class="hover:bg-gray-800/20 transition-colors">
            <td class="py-2.5 px-3 text-center text-gray-400">{{ idx + 1 }}</td>
            <td class="py-2.5 px-3">
              <div class="flex items-center gap-2">
                <span class="font-bold text-gray-100 text-xs">{{ u.username }}</span>
                <span v-if="u.id === profile?.id" class="text-[10px] text-cyan-400 font-normal">{{ t('settings_you') }}</span>
              </div>
              <div v-if="u.role === 'operator'" class="flex items-center gap-1.5 mt-1">
                <span class="px-1.5 py-0.5 rounded text-[9px] bg-cyan-950 text-cyan-300 border border-cyan-800/80 font-bold">{{ t('settings_perms_badge', { count: countEnabled(u.permissions) }) }}</span>
                <span class="px-1.5 py-0.5 rounded text-[9px] font-bold" :class="!u.allowed_server_ids || u.allowed_server_ids.length === 0 ? 'bg-emerald-950 text-emerald-300 border border-emerald-800' : 'bg-amber-950 text-amber-300 border border-amber-800'">
                  {{ !u.allowed_server_ids || u.allowed_server_ids.length === 0 ? t('settings_all_servers') : t('settings_scope_servers', { count: u.allowed_server_ids.length }) }}
                </span>
              </div>
            </td>
            <td class="py-2.5 px-3">
              <span class="text-[10px] font-bold px-2 py-0.5 rounded uppercase" :class="getRoleClass(u.role)">{{ u.role === 'master_admin' ? 'Master Admin' : (u.role === 'operator' ? 'Operator' : 'Viewer') }}</span>
            </td>
            <td class="py-2.5 px-3">
              <div class="flex items-center gap-2">
                <span class="text-[10px] font-bold flex items-center gap-1" :class="u.is_active ? 'text-emerald-400' : 'text-rose-400'">
                  <span class="w-1.5 h-1.5 rounded-full" :class="u.is_active ? 'bg-emerald-400' : 'bg-rose-400'"></span>
                  <span>{{ u.is_active ? t('settings_status_active') : t('settings_status_disabled') }}</span>
                </span>
                <span class="text-gray-600">/</span>
                <span class="text-[10px]" :class="u.totp_enabled ? 'text-emerald-400 font-semibold' : 'text-gray-400'">{{ u.totp_enabled ? '2FA ON' : '2FA OFF' }}</span>
              </div>
            </td>
            <td class="py-2.5 px-3 text-gray-400 text-[11px]">{{ formatTime(u.last_login_at) }}</td>
            <td class="py-2.5 px-3 text-right">
              <div v-if="canActOnUser(u)" class="relative inline-block text-left">
                <button
                  type="button"
                  @click.stop="$emit('toggle-dropdown', u, $event)"
                  class="w-[26px] h-[26px] min-w-[26px] p-0 rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 hover:border-cyan-600/50 text-gray-300 hover:text-cyan-300 transition cursor-pointer flex items-center justify-center shadow-sm"
                  :title="t('settings_col_actions')"
                  aria-label="Actions"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1.5"/><circle cx="12" cy="5" r="1.5"/><circle cx="12" cy="19" r="1.5"/></svg>
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from '../../i18n'
import NocSelect from '../common/NocSelect.vue'

const props = defineProps({
  users: { type: Array, default: () => [] },
  filteredUsers: { type: Array, default: () => [] },
  profile: { type: Object, default: null },
  roleFilter: { type: String, default: '' },
  statusFilter: { type: String, default: '' },
  searchQuery: { type: String, default: '' },
  canActOnUser: { type: Function, required: true },
  formatTime: { type: Function, required: true }
})

defineEmits(['add-user', 'update:roleFilter', 'update:statusFilter', 'update:searchQuery', 'reset-filters', 'toggle-dropdown'])

const { t } = useI18n()
const roleFilterOptions = computed(() => [
  { value: '', label: t('settings_all_roles') },
  ...(props.profile?.is_master_admin ? [{ value: 'master_admin', label: t('settings_role_master_admin') }] : []),
  { value: 'operator', label: t('settings_role_operator') },
  { value: 'viewer', label: t('settings_role_viewer') },
])
const countEnabled = (p) => (p ? Object.values(p).filter(Boolean).length : 0)
const getRoleClass = (r) => (r === 'master_admin' ? 'bg-cyan-950 text-cyan-300 border border-cyan-800' : (r === 'operator' ? 'bg-emerald-950 text-emerald-300 border border-emerald-800' : 'bg-amber-950 text-amber-300 border border-amber-800'))
</script>
