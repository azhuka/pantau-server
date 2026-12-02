<template>
  <div
    class="bg-[#060a15] border-b border-cyan-500/20 px-4 py-2 flex items-center justify-between select-none cursor-default shrink-0 gap-3"
    @dblclick="$emit('toggle-maximize')"
  >
    <div class="flex items-center gap-3 min-w-0">
      <div class="w-7 h-7 rounded bg-cyan-950/80 border border-cyan-400/50 flex items-center justify-center text-cyan-300 font-bold text-sm shadow-[0_0_10px_rgba(56,189,248,0.25)] shrink-0">
        <svg class="w-3.5 h-3.5 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
          <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
          <line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>
        </svg>
      </div>
      <div class="min-w-0">
        <div class="flex items-center gap-2 font-mono flex-wrap sm:flex-nowrap">
          <span class="text-xs text-cyan-400 font-bold">Asset Details:</span>
          <span class="font-extrabold text-gray-100 text-sm tracking-tight truncate">{{ server?.hostname || t('ws_loading_host') }}</span>
          <span
            v-if="server?.is_maintenance"
            class="inline-flex items-center gap-1.5 px-2 py-0.2 rounded text-[11px] font-bold bg-amber-950/80 text-amber-300 border border-amber-600/60 shrink-0 transition"
            :class="canEditMaint ? 'cursor-pointer hover:border-amber-400' : ''"
            @click="canEditMaint ? $emit('open-maintenance') : null"
            :title="canEditMaint ? t('tooltip_view_maint') : t('status_maint')"
          >
            <span class="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse"></span>
            <span>{{ t('status_maint') }}</span>
            <span v-if="canEditMaint" class="text-[10px] text-amber-200 underline font-semibold">{{ t('btn_view') || 'View' }}</span>
          </span>
          <span v-else-if="isOnline" class="inline-flex items-center gap-1 px-2 py-0.2 rounded text-[11px] font-bold bg-emerald-950/80 text-emerald-300 border border-emerald-700/60 shrink-0">
            <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 beacon-live"></span>LIVE
          </span>
          <span v-else class="inline-flex items-center gap-1 px-2 py-0.2 rounded text-[11px] font-bold bg-rose-950/80 text-rose-300 border border-rose-700/60 shrink-0">
            <span class="w-1.5 h-1.5 rounded-full bg-rose-500 radar-critical"></span>DOWN
          </span>
          <span class="text-xs font-mono text-cyan-300 font-semibold shrink-0">({{ server?.ip_address }})</span>
          <span v-if="server?.is_proxmox_ha" class="text-[10px] px-1.5 py-0.2 rounded bg-amber-950/80 text-amber-300 border border-amber-800 font-bold shrink-0" title="Host is protected by Proxmox HA">PROXMOX HA</span>
        </div>
        <div class="text-[11px] text-gray-400 font-mono flex items-center gap-1.5 mt-0.5">
          <span>{{ server?.os_label || 'Linux' }}</span>
          <span class="text-gray-600">·</span>
          <span>Kernel {{ server?.kernel || '-' }}</span>
          <span class="text-gray-600">·</span>
          <span>Agent v{{ server?.agent_version || '-' }}</span>
          <button @click="$emit('refresh')" :disabled="loading" class="ml-1 text-gray-400 hover:text-cyan-300 transition cursor-pointer disabled:opacity-50" :title="t('syncing')">
            <svg class="w-3.5 h-3.5 inline" :class="{ 'animate-spin text-cyan-400': loading }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>
              <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 21h5v-5"/>
            </svg>
          </button>
        </div>
      </div>
    </div>

    <div class="flex items-center gap-2 font-mono shrink-0 ml-auto" @click.stop>
      <div class="flex items-center bg-[#050811] border border-cyan-900/50 rounded p-0.5">
        <button @click="$emit('navigate-host', -1)" class="px-2 py-1 text-xs text-gray-400 hover:text-white hover:bg-gray-800 rounded transition cursor-pointer flex items-center justify-center" title="Previous Server (Hotkeys [ )">
          <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="15 18 9 12 15 6"/></svg>
        </button>

        <div class="relative">
          <button @click="$emit('update:showHostDropdown', !showHostDropdown)" class="px-2.5 py-1 text-xs font-mono text-gray-200 hover:text-cyan-300 flex items-center gap-1.5 transition cursor-pointer font-semibold" :title="t('ws_search_asset')">
            <svg class="w-3.5 h-3.5 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect width="20" height="14" x="2" y="3" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
            <span class="max-w-[130px] truncate">{{ server?.hostname }}</span>
            <span class="text-[10px] text-cyan-400">▾</span>
          </button>

          <div v-if="showHostDropdown" class="absolute right-0 top-full mt-2 w-80 bg-[#080d19] border border-cyan-500/50 rounded-xl shadow-[0_12px_36px_rgba(0,0,0,0.8)] p-2.5 z-[9999] text-xs backdrop-blur-md">
            <div class="relative mb-2">
              <input :value="hostSearchQuery" @input="$emit('update:hostSearchQuery', $event.target.value)" type="text" :placeholder="t('ws_search_asset')" class="w-full bg-[#04060c] border border-cyan-800/80 rounded px-2.5 py-1.5 text-xs text-gray-100 placeholder-gray-500 focus:outline-none focus:border-cyan-400 font-mono" autofocus />
            </div>
            <div class="max-h-60 overflow-y-auto space-y-1 divide-y divide-gray-800/40">
              <div
                v-for="h in filteredHosts"
                :key="h.id"
                @click="$emit('select-host', h.id)"
                class="p-2 rounded hover:bg-cyan-950/40 cursor-pointer flex items-center justify-between transition"
                :class="{ 'bg-cyan-950/70 font-bold border border-cyan-500/40': h.id === currentServerId }"
              >
                <div>
                  <div class="font-mono text-gray-200 flex items-center gap-1.5 text-xs font-semibold">
                    <span class="w-2 h-2 rounded-full" :class="h.is_online ? 'bg-emerald-400 beacon-live' : 'bg-rose-500 radar-critical'"></span>
                    <span>{{ h.hostname }}</span>
                  </div>
                  <div class="text-[11px] text-gray-400 font-mono">{{ h.ip_address }}</div>
                </div>
                <span class="text-[10px] text-gray-400 font-mono uppercase bg-gray-900/60 px-1.5 py-0.5 rounded">{{ h.group_name }}</span>
              </div>
            </div>
          </div>
        </div>

        <button @click="$emit('navigate-host', 1)" class="px-2 py-1 text-xs text-gray-400 hover:text-white hover:bg-gray-800 rounded transition cursor-pointer flex items-center justify-center" title="Next Server (Hotkeys ] )">
          <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="9 18 15 12 9 6"/></svg>
        </button>
      </div>

      <div class="flex items-center bg-[#050811] border border-cyan-900/50 rounded p-0.5 gap-0.5 shrink-0">
        <button
          type="button"
          @click="$emit('open-report')"
          class="w-[26px] h-[26px] rounded text-cyan-300 hover:text-white hover:bg-cyan-950/60 transition cursor-pointer flex items-center justify-center"
          title="Download Full Server Report (CSV / PDF)"
          aria-label="Download Full Server Report"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
        </button>
        <button
          v-if="permissions.can_manage_servers"
          type="button"
          @click="$emit('edit-server')"
          class="w-[26px] h-[26px] rounded text-gray-300 hover:text-cyan-300 hover:bg-cyan-950/60 transition cursor-pointer flex items-center justify-center"
          title="Edit server configuration"
          aria-label="Edit Server"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 3a2.828 2.828 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"/></svg>
        </button>
        <button
          v-if="permissions.can_manage_servers"
          type="button"
          @click="$emit('delete-server')"
          class="w-[26px] h-[26px] rounded text-rose-400 hover:text-rose-300 hover:bg-rose-950/60 transition cursor-pointer flex items-center justify-center"
          title="Delete server from Pantau"
          aria-label="Delete Server"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>
        </button>
      </div>

      <div class="flex items-center gap-1 border-l border-cyan-500/30 pl-2">
        <button @click="$emit('minimize')" class="p-1.5 rounded text-gray-400 hover:text-white hover:bg-gray-800/80 transition cursor-pointer" :title="t('ws_minimize')">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="5" y1="12" x2="19" y2="12"/></svg>
        </button>
        <button @click="$emit('toggle-maximize')" class="p-1.5 rounded text-gray-400 hover:text-white hover:bg-gray-800/80 transition cursor-pointer font-bold text-xs" :title="isMaximized ? t('ws_restore') : t('ws_maximize')">
          <svg v-if="!isMaximized" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect width="18" height="18" x="3" y="3" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/></svg>
          <svg v-else class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect width="13" height="13" x="8" y="3" rx="1.5"/><path d="M4 8H3a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1h11a1 1 0 0 0 1-1v-1"/></svg>
        </button>
        <button @click="$emit('close')" class="p-1.5 rounded text-gray-400 hover:text-rose-400 hover:bg-rose-950/60 transition cursor-pointer" :title="t('ws_close')">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from '../../i18n'

const props = defineProps({
  server: { type: Object, default: null },
  currentUser: { type: Object, default: null },
  permissions: { type: Object, default: () => ({}) },
  isOnline: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  isMaximized: { type: Boolean, default: false },
  showHostDropdown: { type: Boolean, default: false },
  hostSearchQuery: { type: String, default: '' },
  filteredHosts: { type: Array, default: () => [] },
  currentServerId: { type: Number, default: null }
})

defineEmits(['toggle-maximize', 'open-maintenance', 'open-report', 'edit-server', 'delete-server', 'refresh', 'navigate-host', 'update:showHostDropdown', 'update:hostSearchQuery', 'select-host', 'minimize', 'close'])

const { t } = useI18n()
const canEditMaint = computed(() => props.currentUser?.role !== 'viewer' && (props.permissions.can_manage_servers || props.permissions.can_server_control))
</script>
