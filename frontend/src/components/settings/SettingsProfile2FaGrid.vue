<template>
  <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
    <div class="p-4 rounded-xl bg-noc-surface border border-cyan-900/40 relative flex flex-col justify-between font-mono">
      <div>
        <div class="flex items-center justify-between flex-wrap gap-3 pb-3 border-b border-gray-800/80">
          <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-lg bg-cyan-950 border border-cyan-700/50 flex items-center justify-center text-cyan-400">
              <svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
            </div>
            <div>
              <div class="flex items-center gap-2">
                <span class="text-sm font-bold text-gray-100">{{ profile?.username || 'Operator' }}</span>
                <span class="text-[10px] font-bold px-2 py-0.5 rounded uppercase" :class="profile?.is_master_admin ? 'bg-cyan-950 text-cyan-300 border border-cyan-800' : 'bg-gray-800 text-gray-300 border border-gray-700'">
                  {{ profile?.is_master_admin ? 'Master Admin' : profile?.role }}
                </span>
              </div>
              <div class="text-[11px] text-gray-400 mt-0.5">{{ t('settings_col_last_login') }}: {{ formatTime(profile?.last_login_at) }}</div>
            </div>
          </div>

          <div class="flex items-center gap-2">
            <button
              v-if="profile && profile.role !== 'viewer'"
              @click="$emit('edit-self')"
              class="px-3 py-1.5 rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 hover:border-cyan-600/50 text-xs text-gray-200 hover:text-cyan-300 transition cursor-pointer flex items-center gap-1.5 font-bold shadow-sm"
              :title="t('settings_btn_edit')"
            >
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
              <span>{{ t('settings_btn_edit') || 'Edit' }}</span>
            </button>
            <button
              v-if="profile"
              type="button"
              @click="$emit('logout-all')"
              class="px-3 py-1.5 rounded bg-rose-950/70 hover:bg-rose-900 border border-rose-800/80 text-xs text-rose-200 transition cursor-pointer flex items-center gap-1.5 font-bold shadow-sm"
              title="Revoke all active sessions on every device"
            >
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
              <span>Logout All Devices</span>
            </button>
          </div>
        </div>

        <div class="mt-3 space-y-1.5 text-xs text-gray-300">
          <div class="flex justify-between items-center py-0.5">
            <span class="text-gray-400">{{ t('settings_col_status') }}:</span>
            <span class="text-emerald-400 font-bold flex items-center gap-1">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
              <span>{{ t('settings_status_active') }}</span>
            </span>
          </div>
          <div class="flex justify-between items-center py-0.5">
            <span class="text-gray-400">{{ t('settings_password_changed_at') || 'Password Changed:' }}</span>
            <span class="text-gray-300 font-mono text-[11px]">{{ profile?.password_changed_at ? formatTime(profile.password_changed_at) : (t('settings_never_changed') || 'Never') }}</span>
          </div>
          <div v-if="profile?.role === 'operator'" class="pt-2 border-t border-gray-800/60">
            <div class="text-[11px] font-bold text-cyan-400 mb-1">Active Permissions:</div>
            <div class="flex flex-wrap gap-1">
              <span v-for="(val, k) in profile?.permissions || {}" :key="k" v-show="val" class="px-1.5 py-0.5 rounded text-[9.5px] bg-cyan-950 text-cyan-300 border border-cyan-800/80 font-bold">
                {{ t('perm_' + k) || k }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="p-4 rounded-xl bg-noc-surface border border-cyan-900/40 relative flex flex-col justify-between font-mono">
      <div>
        <div class="flex items-center justify-between pb-3 border-b border-gray-800/80">
          <div class="flex items-center gap-2.5">
            <div class="w-8 h-8 rounded-lg bg-cyan-950/80 border border-cyan-800/60 flex items-center justify-center text-cyan-400">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
            </div>
            <div>
              <h3 class="text-xs font-bold text-gray-200 uppercase tracking-wider">{{ t('settings_2fa_title') }}</h3>
              <p class="text-[10px] text-gray-400">{{ t('settings_2fa_standard') }}</p>
            </div>
          </div>
          <span class="text-[10px] font-bold px-2 py-0.5 rounded" :class="profile?.totp_enabled ? 'bg-emerald-950 text-emerald-300 border border-emerald-800' : 'bg-amber-950 text-amber-300 border border-amber-800'">
            {{ profile?.totp_enabled ? t('settings_2fa_active_badge') : t('settings_2fa_disabled_badge') }}
          </span>
        </div>

        <p class="text-xs text-gray-300 mt-3 leading-relaxed">{{ profile?.totp_enabled ? t('settings_2fa_enabled_desc') : t('settings_2fa_disabled_desc') }}</p>

        <div v-if="profile?.totp_enabled" class="mt-2.5 p-2 rounded bg-noc-card border border-cyan-900/50 flex items-center justify-between text-xs">
          <span class="text-gray-400">Backup Recovery Codes:</span>
          <span class="font-bold text-cyan-300">{{ t('settings_2fa_recovery_codes_left', { count: profile?.recovery_codes_count ?? 8 }) }}</span>
        </div>
      </div>

      <div class="mt-4 pt-3 border-t border-gray-800/80 flex items-center justify-between flex-wrap gap-2">
        <span class="text-[11px] text-gray-400">{{ profile?.totp_enabled ? t('settings_2fa_status_protected') : t('settings_2fa_status_unprotected') }}</span>
        <div class="flex items-center gap-2">
          <button v-if="!profile?.totp_enabled && profile?.role !== 'viewer'" @click="$emit('setup-2fa')" class="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold transition cursor-pointer flex items-center gap-1.5">
            <span>{{ t('settings_2fa_enable_btn') }}</span>
          </button>
          <template v-else-if="profile?.totp_enabled">
            <button type="button" @click="$emit('regenerate-recovery')" class="px-2.5 py-1.5 rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 hover:border-cyan-600/50 text-gray-300 hover:text-cyan-300 text-xs font-bold transition cursor-pointer" :title="t('settings_2fa_btn_regenerate')">
              {{ t('settings_2fa_btn_regenerate') || 'Regenerate Codes' }}
            </button>
            <button type="button" @click="$emit('disable-2fa')" class="px-3 py-1.5 rounded bg-rose-950/80 hover:bg-rose-900 border border-rose-800 text-rose-300 text-xs font-bold transition cursor-pointer">
              <span>{{ t('settings_2fa_disable_btn') }}</span>
            </button>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from '../../i18n'

defineProps({
  profile: { type: Object, default: null },
  formatTime: { type: Function, required: true }
})

defineEmits(['edit-self', 'setup-2fa', 'regenerate-recovery', 'disable-2fa', 'logout-all'])

const { t } = useI18n()
</script>
