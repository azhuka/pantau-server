<template>
  <Teleport to="body">
    <div
      v-if="server"
      @click.stop
      :style="dropdownStyle"
      class="bg-noc-surface border border-cyan-500/50 rounded-lg shadow-lg p-1.5 z-[9999] text-xs font-mono text-left transition-all select-none min-w-[215px] max-w-[calc(100vw-16px)] overflow-hidden"
    >
      <button
        type="button"
        @click="$emit('open-workspace', server)"
        :title="t('tooltip_view')"
        class="w-full px-2.5 py-1.5 rounded hover:bg-cyan-950/70 text-cyan-300 hover:text-white flex items-center gap-2.5 text-left whitespace-nowrap transition cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>
        <span class="truncate">{{ t('act_server_details') }}</span>
      </button>

      <button
        v-if="permissions.can_probing !== false"
        type="button"
        @click="$emit('probe-node', server)"
        :title="t('tooltip_sync')"
        class="w-full px-2.5 py-1.5 rounded hover:bg-cyan-950/70 text-emerald-300 hover:text-white flex items-center gap-2.5 text-left whitespace-nowrap transition cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-emerald-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 21h5v-5"/></svg>
        <span class="truncate">{{ t('act_sync_telemetry') }}</span>
      </button>

      <div class="border-t border-cyan-950/80 my-1"></div>

      <button
        v-if="permissions.can_server_control || permissions.can_manage_servers"
        type="button"
        @click="$emit('edit-host', server)"
        class="w-full px-2.5 py-1.5 rounded hover:bg-cyan-950/70 text-gray-200 hover:text-cyan-300 flex items-center gap-2.5 transition cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-amber-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/><path d="m15 5 4 4"/></svg>
        <span>{{ t('act_edit_host') }}</span>
      </button>

      <button
        v-if="permissions.can_manage_servers || permissions.can_server_control"
        type="button"
        @click="$emit('edit-note', server)"
        class="w-full px-2.5 py-1.5 rounded hover:bg-cyan-950/70 text-gray-200 hover:text-cyan-300 flex items-center gap-2.5 transition cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-sky-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/><line x1="16" x2="8" y1="13" y2="13"/><line x1="16" x2="8" y1="17" y2="17"/><line x1="10" x2="8" y1="9" y2="9"/></svg>
        <span>{{ t('act_edit_host_note') }}</span>
      </button>

      <button
        v-if="permissions.can_server_control || permissions.can_manage_servers"
        type="button"
        @click="$emit('test-connection', server)"
        class="w-full px-2.5 py-1.5 rounded hover:bg-cyan-950/70 text-gray-200 hover:text-cyan-300 flex items-center gap-2.5 transition cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-yellow-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
        <span>{{ t('act_test_conn') }}</span>
      </button>

      <button
        v-if="permissions.can_server_control"
        type="button"
        @click="$emit('inject-key', server)"
        class="w-full px-2.5 py-1.5 rounded hover:bg-cyan-950/70 text-gray-200 hover:text-cyan-300 flex items-center gap-2.5 transition cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-amber-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6"/><path d="m15.5 7.5 3 3L22 7l-3-3"/></svg>
        <span>{{ t('act_inject_key') }}</span>
      </button>

      <div v-if="permissions.can_server_control" class="border-t border-cyan-950/80 my-1"></div>

      <button
        v-if="permissions.can_server_control"
        type="button"
        @click="$emit('delete-host', server)"
        class="w-full px-2.5 py-1.5 rounded hover:bg-rose-950/40 text-rose-400 hover:text-rose-300 flex items-center gap-2.5 transition cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-rose-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>
        <span>{{ t('act_delete_host') }}</span>
      </button>
    </div>
  </Teleport>
</template>

<script setup>
import { useI18n } from '../../i18n'

defineProps({
  server: { type: Object, default: null },
  dropdownStyle: { type: Object, default: () => ({}) },
  permissions: { type: Object, default: () => ({}) }
})

defineEmits(['open-workspace', 'probe-node', 'edit-host', 'edit-note', 'test-connection', 'inject-key', 'delete-host'])

const { t } = useI18n()
</script>
