<template>
  <div class="p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 bg-noc-surface/40">
    <div v-if="servers.length === 0" class="col-span-full py-12 text-center text-gray-400 font-mono text-xs">
      <div class="flex flex-col items-center justify-center gap-1.5">
        <svg class="w-8 h-8 text-gray-600 mb-1" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
          <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
          <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
          <line x1="6" y1="6" x2="6.01" y2="6"/>
          <line x1="6" y1="18" x2="6.01" y2="18"/>
        </svg>
        <div class="font-bold text-gray-200">{{ t('assets_empty_title') }}</div>
        <div class="text-gray-400 max-w-sm">{{ t('dash_assets_empty') }}</div>
      </div>
    </div>

    <div
      v-for="s in servers"
      :key="s.id"
      @click="$emit('inspect-node', s.id)"
      class="hud-tactical-card p-3.5 rounded-lg transition-all cursor-pointer group flex flex-col justify-between hover:border-cyan-400/60"
    >
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>

      <div>
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2 truncate">
            <span class="w-2 h-2 rounded-full shrink-0" :class="nodeDotClass(s)"></span>
            <span class="font-bold text-gray-100 text-sm truncate group-hover:text-cyan-300 transition font-mono">{{ s.hostname }}</span>
          </div>
          <span class="text-[10px] font-mono text-gray-500 uppercase">{{ s.group_name || t('flt_ungrouped') }}</span>
        </div>
        <div class="text-xs text-cyan-400 font-mono mt-1 truncate font-semibold">{{ s.ip_address }}</div>
      </div>

      <div class="mt-3.5 space-y-2 text-xs font-mono">
        <div>
          <div class="flex items-center justify-between text-gray-400 mb-1">
            <span>CPU LOAD</span>
            <span class="text-gray-200 font-bold">{{ (s.cpu || 0).toFixed(1) }}%</span>
          </div>
          <div class="cyber-bar-track">
            <div class="cyber-bar-fill-cyan" :style="{ width: `${Math.min(s.cpu || 0, 100)}%` }"></div>
          </div>
        </div>

        <div>
          <div class="flex items-center justify-between text-gray-400 mb-1">
            <span>RAM MEM</span>
            <span class="text-gray-200 font-bold">{{ (s.mem_pct || 0).toFixed(1) }}%</span>
          </div>
          <div class="cyber-bar-track">
            <div class="cyber-bar-fill-emerald" :style="{ width: `${Math.min(s.mem_pct || 0, 100)}%` }"></div>
          </div>
        </div>

        <div v-if="s.linked_endpoints && s.linked_endpoints.length" class="pt-2 border-t border-cyan-500/10 space-y-1">
          <div class="text-[10px] text-gray-400 uppercase font-bold tracking-wider">Linked Endpoints ({{ s.linked_endpoints.length }})</div>
          <div v-for="ep in s.linked_endpoints" :key="ep.id" class="flex items-center justify-between gap-2 text-[11px]">
            <div class="flex items-center gap-1.5 min-w-0">
              <span class="w-1.5 h-1.5 rounded-full shrink-0" :class="ep.status === 'up' ? 'bg-emerald-400' : (ep.status === 'down' ? 'bg-rose-500' : (ep.status === 'degraded' ? 'bg-amber-400' : 'bg-gray-500'))"></span>
              <span class="text-gray-300 truncate">{{ ep.name }}</span>
            </div>
            <span class="text-[10px] shrink-0" :class="ep.status === 'up' ? 'text-emerald-400' : (ep.status === 'down' ? 'text-rose-400 font-bold' : 'text-amber-300')">
              {{ ep.status.toUpperCase() }}{{ ep.last_latency_ms !== null ? ` · ${ep.last_latency_ms}ms` : '' }}
            </span>
          </div>
        </div>
      </div>

      <div class="mt-3 pt-2 border-t border-cyan-500/10 flex items-center justify-between text-[11px] font-mono text-gray-400">
        <span>UP · {{ formatUptime(s.uptime_secs, locale) }}</span>
        <div v-if="s.active_problems_count > 0" class="inline-flex items-center gap-1">
          <span v-if="s.danger_count > 0" class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-rose-950 text-rose-300 border border-rose-700 radar-critical" :title="s.danger_msgs">{{ s.danger_count }}</span>
          <span v-if="s.critical_count > 0" class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-orange-950 text-orange-300 border border-orange-700 radar-critical" :title="s.critical_msgs">{{ s.critical_count }}</span>
          <span v-if="s.warning_count > 0" class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-amber-950 text-amber-300 border border-amber-700 radar-warning" :title="s.warning_msgs">{{ s.warning_count }}</span>
          <span v-if="s.info_count > 0" class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-sky-950 text-sky-300 border border-sky-700" :title="s.info_msgs">{{ s.info_count }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from '../../i18n'
import { formatUptime } from '../../utils/formatters'

defineProps({
  servers: { type: Array, default: () => [] }
})

defineEmits(['inspect-node'])

const { t, locale } = useI18n()

function nodeDotClass(s) {
  if (!s.is_online) return 'bg-rose-500 radar-critical'
  if (s.is_maintenance) return 'bg-amber-400 animate-pulse'
  if (s.danger_count > 0) return 'bg-rose-400 radar-critical'
  if (s.critical_count > 0) return 'bg-orange-400 radar-critical'
  if (s.warning_count > 0) return 'bg-amber-400 radar-warning'
  return 'bg-emerald-400 beacon-live'
}
</script>
