<template>
  <div
    v-if="permissions.can_terminal || permissions.can_file_manager || permissions.can_manage_servers || permissions.can_server_control || permissions.can_apt"
    class="bg-noc-surface border-b border-noc-border px-4 py-2 flex items-center justify-end select-none shrink-0 flex-wrap gap-2"
  >
    <div
      class="flex items-center bg-noc-void border border-noc-border rounded-md p-0.5 gap-0.5 flex-wrap ml-auto"
    >
      <button
        v-if="permissions.can_terminal"
        :disabled="!isOnline"
        @click="isOnline && $emit('open-terminal')"
        class="h-[28px] px-2.5 rounded transition flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap"
        :class="!isOnline ? 'opacity-[0.38] cursor-not-allowed text-gray-500' : (isTerminalOpen ? 'cursor-pointer bg-cyan-950/90 text-cyan-300 border border-cyan-500/70' : 'cursor-pointer text-gray-200 hover:text-cyan-300 hover:bg-cyan-950/60')"
        :title="!isOnline ? 'Host offline: terminal unavailable' : t('tooltip_terminal_btn')"
        :aria-label="t('toolbar_terminal')"
      >
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
        <span>Terminal</span>
      </button>
      <button
        v-if="permissions.can_file_manager"
        :disabled="!isOnline"
        @click="isOnline && $emit('open-file-manager')"
        class="h-[28px] px-2.5 rounded transition flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap"
        :class="!isOnline ? 'opacity-[0.38] cursor-not-allowed text-gray-500' : 'cursor-pointer text-gray-200 hover:text-cyan-300 hover:bg-cyan-950/60'"
        :title="!isOnline ? 'Host offline: file manager unavailable' : t('tooltip_fm_btn')"
        :aria-label="t('toolbar_fm')"
      >
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/></svg>
        <span>File Manager</span>
      </button>
      <button
        v-if="permissions.can_manage_servers || permissions.can_server_control"
        @click="$emit('open-maintenance')"
        class="h-[28px] px-2.5 rounded transition cursor-pointer flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap relative"
        :class="server?.is_maintenance ? 'bg-amber-950/90 text-amber-300 border border-amber-500/80' : 'text-gray-300 hover:text-amber-300 hover:bg-amber-950/40'"
        :title="server?.is_maintenance ? 'Maintenance Mode is active — new alerts are muted. Click to adjust or disable.' : t('tooltip_maint_btn')"
        :aria-label="t('toolbar_maint')"
      >
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
        <span>{{ server?.is_maintenance ? 'Maintenance ON' : 'Maintenance Mode' }}</span>
        <span v-if="server?.is_maintenance" class="w-1.5 h-1.5 rounded-full bg-amber-400"></span>
      </button>

      <span
        v-if="(permissions.can_terminal || permissions.can_file_manager || permissions.can_manage_servers || permissions.can_server_control) && (permissions.can_apt || permissions.can_server_control)"
        class="w-px h-4 bg-slate-800 mx-0.5"
        aria-hidden="true"
      ></span>

      <button
        v-if="permissions.can_apt"
        @click="$emit('os-update')"
        :disabled="!isOnline || aptTaskRunning"
        class="h-[28px] px-2.5 rounded transition flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap"
        :class="(!isOnline || aptTaskRunning) ? 'text-gray-500 opacity-[0.38] cursor-not-allowed' : 'text-emerald-400 hover:bg-emerald-950/60 cursor-pointer'"
        :title="!isOnline ? 'Host offline: Update OS unavailable' : (aptTaskRunning ? 'Package task already running' : t('tooltip_update_btn'))"
        :aria-label="t('toolbar_update_os')"
      >
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 21h5v-5"/></svg>
        <span>Update OS</span>
      </button>
      <button
        v-if="permissions.can_apt"
        @click="$emit('os-upgrade')"
        :disabled="!isOnline || aptTaskRunning || (server?.apt_upgradable || 0) <= 0"
        class="h-[28px] px-2.5 rounded transition flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap"
        :class="(!isOnline || aptTaskRunning || (server?.apt_upgradable || 0) <= 0) ? 'text-gray-500 opacity-[0.38] cursor-not-allowed' : 'text-amber-300 bg-amber-950/70 border border-amber-700/60 hover:bg-amber-900/70 cursor-pointer'"
        :title="!isOnline ? 'Host offline: Upgrade OS unavailable' : (aptTaskRunning ? 'Package task already running' : ((server?.apt_upgradable || 0) <= 0 ? 'No package updates available' : `${t('tooltip_upgrade_btn')} (${server?.apt_upgradable})`))"
        :aria-label="t('toolbar_upgrade_os')"
      >
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
        <span>{{ (server?.apt_upgradable || 0) > 0 ? `Upgrade OS (${server?.apt_upgradable})` : 'Upgrade OS' }}</span>
      </button>
      <button
        v-if="permissions.can_server_control"
        @click="$emit('guardrail-confirm', 'reboot')"
        :disabled="!isOnline"
        class="h-[28px] px-2.5 rounded transition flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap"
        :class="!isOnline ? 'text-gray-500 opacity-[0.38] cursor-not-allowed' : 'text-amber-400 hover:bg-amber-950/60 cursor-pointer'"
        :title="!isOnline ? 'Host offline: Reboot unavailable' : t('tooltip_reboot_btn')"
        :aria-label="t('toolbar_reboot')"
      >
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>
        <span>Reboot</span>
      </button>
      <button
        v-if="permissions.can_server_control && server?.is_proxmox_ha"
        disabled
        class="h-[28px] px-2.5 text-gray-500 bg-gray-900/50 rounded cursor-not-allowed opacity-[0.38] border border-dashed border-rose-900 flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap"
        :title="t('tooltip_poweroff_ha_blocked')"
        :aria-label="t('toolbar_poweroff')"
      >
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18.36 6.64a9 9 0 1 1-12.73 0"/><line x1="12" y1="2" x2="12" y2="12"/></svg>
        <span>Power OFF</span>
      </button>
      <button
        v-else-if="permissions.can_server_control"
        @click="$emit('guardrail-confirm', 'poweroff')"
        :disabled="!isOnline"
        class="h-[28px] px-2.5 rounded transition flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap"
        :class="!isOnline ? 'text-gray-500 opacity-[0.38] cursor-not-allowed' : 'text-rose-400 hover:bg-rose-950/60 cursor-pointer'"
        :title="!isOnline ? 'Host offline: Power OFF unavailable' : t('tooltip_poweroff_btn')"
        :aria-label="t('toolbar_poweroff')"
      >
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18.36 6.64a9 9 0 1 1-12.73 0"/><line x1="12" y1="2" x2="12" y2="12"/></svg>
        <span>Power OFF</span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from '../../i18n'

defineProps({
  server: { type: Object, default: null },
  permissions: { type: Object, default: () => ({}) },
  isOnline: { type: Boolean, default: false },
  isTerminalOpen: { type: Boolean, default: false },
  aptTaskRunning: { type: Boolean, default: false },
  isViewer: { type: Boolean, default: false }
})

defineEmits(['open-ai-health', 'open-terminal', 'open-file-manager', 'open-maintenance', 'os-update', 'os-upgrade', 'guardrail-confirm'])

const { t } = useI18n()
</script>
