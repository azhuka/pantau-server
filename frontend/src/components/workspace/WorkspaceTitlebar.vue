<template>
  <div class="bg-noc-surface rounded-xl px-4 py-3 flex items-center justify-between flex-wrap xl:flex-nowrap select-none cursor-default gap-3">
    <div class="flex items-center gap-3 min-w-0">
      <div class="w-8 h-8 rounded-md bg-noc-card border border-noc-border flex items-center justify-center text-cyan-400 font-bold text-sm shrink-0">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
          <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
          <line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>
        </svg>
      </div>

      <div class="min-w-0">
        <div class="flex items-center gap-2 flex-wrap sm:flex-nowrap">
          <span class="font-bold text-gray-100 text-[15px] tracking-tight truncate">{{ server?.hostname || t('ws_loading_host') }}</span>
          <span
            v-if="server?.is_maintenance"
            class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-950/80 text-amber-300 border border-amber-600/60 shrink-0 transition leading-none"
            :class="canEditMaint ? 'cursor-pointer hover:border-amber-400' : ''"
            @click="canEditMaint ? $emit('open-maintenance') : null"
            :title="canEditMaint ? t('tooltip_view_maint') : t('status_maint')"
          >
            <span class="w-1.5 h-1.5 rounded-full bg-amber-400"></span>
            <span>{{ t('status_maint') }}</span>
            <span v-if="canEditMaint" class="text-[10px] text-amber-200 underline font-semibold">{{ t('btn_view') || 'View' }}</span>
          </span>
          <span v-else-if="isOnline" class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-semibold bg-emerald-950/80 text-emerald-300 border border-emerald-700/60 shrink-0 leading-none">
            <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>Online
          </span>
          <span v-else class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-semibold bg-rose-950/80 text-rose-300 border border-rose-700/60 shrink-0 leading-none">
            <span class="w-1.5 h-1.5 rounded-full bg-rose-500"></span>Offline
          </span>
          <span class="text-xs font-mono text-cyan-300 font-medium shrink-0">{{ server?.ip_address }}</span>
          <span v-if="server?.is_proxmox_ha" class="text-[10px] px-1.5 py-0.5 rounded bg-amber-950/80 text-amber-300 border border-amber-800/80 font-semibold shrink-0 leading-none" title="Host is protected by Proxmox HA">Proxmox HA</span>
        </div>
        <div class="text-[11px] text-noc-muted font-mono flex items-center gap-1.5 mt-0.5">
          <span>{{ server?.os_label || 'Linux' }}</span>
          <span class="opacity-50">·</span>
          <span>Kernel {{ server?.kernel || '-' }}</span>
          <span class="opacity-50">·</span>
          <span>Agent v{{ server?.agent_version || '-' }}</span>
          <button @click="$emit('refresh')" :disabled="loading" class="ml-1 text-noc-muted hover:text-cyan-300 transition cursor-pointer disabled:opacity-50" :title="loading ? t('syncing') : (t('dash_sync_tooltip') || 'Refresh')" :aria-label="loading ? t('syncing') : (t('dash_sync_tooltip') || 'Refresh')">
            <svg class="w-3.5 h-3.5 inline" :class="{ 'animate-spin text-cyan-400': loading }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>
              <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 21h5v-5"/>
            </svg>
          </button>
        </div>
      </div>
    </div>

    <div class="flex items-center gap-2 shrink-0 ml-auto flex-wrap" @click.stop>
      <slot name="actions" />

      <div class="flex items-center bg-noc-void border border-noc-border rounded-md p-0.5">
        <button @click="$emit('navigate-host', -1)" class="px-2 py-1 text-xs text-gray-400 hover:text-white hover:bg-gray-800 rounded transition cursor-pointer flex items-center justify-center" title="Previous server ([)" aria-label="Previous server ([)">
          <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="15 18 9 12 15 6"/></svg>
        </button>

        <div class="relative">
          <button @click="$emit('update:showHostDropdown', !showHostDropdown)" class="px-2.5 py-1 text-xs font-mono text-gray-200 hover:text-cyan-300 flex items-center gap-1.5 transition cursor-pointer font-semibold" :title="t('ws_search_asset')">
            <svg class="w-3.5 h-3.5 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect width="20" height="14" x="2" y="3" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
            <span class="max-w-[130px] truncate">{{ server?.hostname }}</span>
            <span class="text-[10px] text-cyan-400">▾</span>
          </button>

          <div v-if="showHostDropdown" class="absolute right-0 top-full mt-2 w-80 bg-noc-surface border border-slate-700 rounded-md shadow-lg p-2.5 z-[9999] text-xs">
            <div class="relative mb-2">
              <input :value="hostSearchQuery" @input="$emit('update:hostSearchQuery', $event.target.value)" type="text" :placeholder="t('ws_search_asset')" class="w-full bg-noc-void border border-slate-700 rounded-md px-2.5 py-1.5 text-xs text-gray-100 placeholder-gray-500 focus:outline-none focus:border-cyan-500" autofocus />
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
                    <span class="w-2 h-2 rounded-full" :class="h.is_online ? 'bg-emerald-400' : 'bg-rose-500'"></span>
                    <span>{{ h.hostname }}</span>
                  </div>
                  <div class="text-[11px] text-gray-400 font-mono">{{ h.ip_address }}</div>
                </div>
                <span class="text-[10px] text-gray-400 font-mono uppercase bg-gray-900/60 px-1.5 py-0.5 rounded">{{ h.group_name }}</span>
              </div>
            </div>
          </div>
        </div>

        <button @click="$emit('navigate-host', 1)" class="px-2 py-1 text-xs text-gray-400 hover:text-white hover:bg-gray-800 rounded transition cursor-pointer flex items-center justify-center" title="Next server (])" aria-label="Next server (])">
          <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="9 18 15 12 9 6"/></svg>
        </button>
      </div>

      <div class="flex items-center gap-1 border-l border-noc-border pl-2">
        <button @click="$emit('minimize')" class="p-1.5 rounded text-noc-muted hover:text-noc-text hover:bg-noc-card-hover transition cursor-pointer" :title="t('ws_minimize')" :aria-label="t('ws_minimize')">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="5" y1="12" x2="19" y2="12"/></svg>
        </button>
        <button @click="$emit('close')" class="p-1.5 rounded text-noc-muted hover:text-rose-400 hover:bg-rose-950/60 transition cursor-pointer" :title="t('ws_close')" :aria-label="t('ws_close')">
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
