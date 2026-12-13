<script setup>
import { useI18n } from '../../../i18n'

const { t } = useI18n()

defineProps({
  openActId: { type: [Number, String], default: null },
  activeActProb: { type: Object, default: null },
  actDropdownStyle: { type: Object, default: () => ({}) },
  hasPerm: { type: Function, required: true },
  getAttackerIps: { type: Function, required: true },
})

const emit = defineEmits([
  'close',
  'open-detail',
  'switch-tab',
  'restart-service',
  'terminate-ssh',
  'approve-ssh',
  'block-ips',
  'update-agent',
  'unack',
  'ack',
  'unignore',
  'open-ignore',
])
</script>

<template>
  <Teleport to="body">
    <div
      v-if="openActId && activeActProb"
      @click.stop
      :style="actDropdownStyle"
      class="rounded-md bg-noc-surface border border-gray-700 shadow-2xl py-1 z-[100005] text-xs font-mono min-w-[185px]"
    >
      <button @click="emit('open-detail', activeActProb); emit('close')" class="w-full text-left px-3 py-1.5 hover:bg-cyan-950/50 text-cyan-300 flex items-center gap-2 cursor-pointer">
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        <span>Incident Details</span>
      </button>

      <button v-if="activeActProb.log_unit" @click="emit('switch-tab', 'logs'); emit('close')" class="w-full text-left px-3 py-1.5 hover:bg-gray-800 text-gray-200 flex items-center gap-2 cursor-pointer">
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
        <span>{{ activeActProb.log_unit === 'AUTH' ? 'View Auth Logs' : 'View Unit Logs' }}</span>
      </button>

      <!-- Direct Context-Aware Mitigation -->
      <template v-if="!activeActProb.resolved_at">
        <button
          v-if="activeActProb.key?.startsWith('ssh_active_session:')"
          @click="emit('approve-ssh', activeActProb); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-emerald-950/60 text-emerald-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60 font-bold"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>
          <span>Approve SSH Access</span>
        </button>

        <button
          v-if="activeActProb.action === 'restart_service' && hasPerm('can_services')"
          @click="emit('restart-service', activeActProb); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-cyan-950/50 text-cyan-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
          <span>Restart Service</span>
        </button>

        <button
          v-else-if="activeActProb.action === 'terminate_session' && hasPerm('can_users_sys')"
          @click="emit('terminate-ssh', activeActProb.id); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-rose-950/60 text-rose-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
          <span>Terminate Session</span>
        </button>

        <button
          v-else-if="activeActProb.action === 'block_ip' && hasPerm('can_firewall') && getAttackerIps(activeActProb).length > 0"
          @click="emit('block-ips', activeActProb); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-rose-950/60 text-rose-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
          <span>Block {{ getAttackerIps(activeActProb).length }} Attacker IP(s)</span>
        </button>

        <button
          v-else-if="activeActProb.action === 'apt_update' && hasPerm('can_apt')"
          @click="emit('switch-tab', 'packages'); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-cyan-950/50 text-cyan-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="8 17 12 21 16 17"/><line x1="12" y1="12" x2="12" y2="21"/><path d="M20.88 18.09A5 5 0 0 0 18 9h-1.26A8 8 0 1 0 3 16.29"/></svg>
          <span>Open Packages</span>
        </button>

        <button
          v-else-if="activeActProb.action === 'fim_view'"
          @click="emit('switch-tab', 'fim'); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-cyan-950/50 text-cyan-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>
          <span>Review File Integrity</span>
        </button>

        <button
          v-else-if="activeActProb.action === 'update_agent' && hasPerm('can_ota')"
          @click="emit('update-agent'); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-cyan-950/50 text-cyan-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
          <span>Update Agent (OTA)</span>
        </button>

        <button
          v-else-if="activeActProb.action === 'inspect_processes'"
          @click="emit('switch-tab', 'processes'); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-cyan-950/50 text-cyan-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
          <span>Inspect Processes</span>
        </button>

        <button
          v-else-if="activeActProb.action === 'inspect_storage'"
          @click="emit('switch-tab', 'overview'); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-cyan-950/50 text-cyan-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>
          <span>Inspect Storage</span>
        </button>

        <!-- Ack / Unack -->
        <button
          v-if="activeActProb.acknowledged_by"
          @click="emit('unack', activeActProb.id); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-gray-800 text-emerald-400 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
          :title="t('dash_acked_by', { user: activeActProb.acknowledged_by })"
        >
          <svg class="w-3.5 h-3.5 shrink-0 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
          <span>Unacknowledge</span>
        </button>
        <button
          v-else
          @click="emit('ack', activeActProb.id); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-gray-800 text-gray-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
          <span>Acknowledge</span>
        </button>

        <!-- Ignore / Unignore -->
        <button
          v-if="activeActProb.is_ignored"
          @click="emit('unignore', activeActProb.id); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-gray-800 text-gray-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
          <span>Unignore</span>
        </button>
        <button
          v-else
          @click="emit('open-ignore', activeActProb); emit('close')"
          class="w-full text-left px-3 py-1.5 hover:bg-amber-950/50 text-amber-300 flex items-center gap-2 cursor-pointer border-t border-gray-800/60"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><line x1="2" y1="2" x2="22" y2="22"/></svg>
          <span>Ignore Incident</span>
        </button>
      </template>
    </div>
  </Teleport>
</template>
