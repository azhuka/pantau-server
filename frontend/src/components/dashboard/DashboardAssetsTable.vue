<template>
  <div class="overflow-x-auto">
    <table class="w-full text-left text-xs border-collapse">
      <thead>
        <tr class="border-b border-noc-border font-semibold text-noc-muted bg-noc-surface select-none">
          <th @click="$emit('sort', 'hostname')" class="pl-4 pr-3 cursor-pointer hover:text-noc-accent transition whitespace-nowrap" :class="[padClass, sortCol === 'hostname' ? 'text-noc-accent' : '']">
            <span class="inline-flex items-center gap-1">{{ t('col_server') }}
              <svg v-if="sortCol === 'hostname'" class="w-3 h-3 text-noc-accent inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path :d="sortAsc ? 'm18 15-6-6-6 6' : 'm6 9 6 6 6-6'"/></svg>
              <svg v-else class="w-2.5 h-2.5 text-noc-muted opacity-50 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg>
            </span>
          </th>
          <th class="px-3 text-center whitespace-nowrap" :class="padClass">{{ t('col_status') }}</th>
          <th class="px-3 text-center whitespace-nowrap" :class="padClass">{{ t('dash_col_env') }}</th>
          <th class="px-3.5 whitespace-nowrap" :class="padClass">{{ t('dash_col_platform_ip') }}</th>
          <th @click="$emit('sort', 'uptime')" class="px-3.5 text-center cursor-pointer hover:text-noc-accent transition whitespace-nowrap" :class="[padClass, sortCol === 'uptime' ? 'text-noc-accent' : '']">
            <span class="inline-flex items-center gap-1">{{ t('col_uptime') }}
              <svg v-if="sortCol === 'uptime'" class="w-3 h-3 text-noc-accent inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path :d="sortAsc ? 'm18 15-6-6-6 6' : 'm6 9 6 6 6-6'"/></svg>
              <svg v-else class="w-2.5 h-2.5 text-noc-muted opacity-50 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg>
            </span>
          </th>
          <th @click="$emit('sort', 'cpu')" class="px-3.5 text-center cursor-pointer hover:text-noc-accent transition whitespace-nowrap" :class="[padClass, sortCol === 'cpu' ? 'text-noc-accent' : '']">
            <span class="inline-flex items-center gap-1">{{ t('dash_col_cpu') }}
              <svg v-if="sortCol === 'cpu'" class="w-3 h-3 text-noc-accent inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path :d="sortAsc ? 'm18 15-6-6-6 6' : 'm6 9 6 6 6-6'"/></svg>
              <svg v-else class="w-2.5 h-2.5 text-noc-muted opacity-50 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg>
            </span>
          </th>
          <th @click="$emit('sort', 'ram')" class="px-3.5 text-center cursor-pointer hover:text-noc-accent transition whitespace-nowrap" :class="[padClass, sortCol === 'ram' ? 'text-noc-accent' : '']">
            <span class="inline-flex items-center gap-1">{{ t('dash_col_ram') }}
              <svg v-if="sortCol === 'ram'" class="w-3 h-3 text-noc-accent inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path :d="sortAsc ? 'm18 15-6-6-6 6' : 'm6 9 6 6 6-6'"/></svg>
              <svg v-else class="w-2.5 h-2.5 text-noc-muted opacity-50 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg>
            </span>
          </th>
          <th @click="$emit('sort', 'storage')" class="px-3.5 text-center cursor-pointer hover:text-noc-accent transition whitespace-nowrap" :class="[padClass, sortCol === 'storage' ? 'text-noc-accent' : '']">
            <span class="inline-flex items-center gap-1">{{ t('dash_col_storage') }}
              <svg v-if="sortCol === 'storage'" class="w-3 h-3 text-noc-accent inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path :d="sortAsc ? 'm18 15-6-6-6 6' : 'm6 9 6 6 6-6'"/></svg>
              <svg v-else class="w-2.5 h-2.5 text-noc-muted opacity-50 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg>
            </span>
          </th>
          <th class="px-3 text-center whitespace-nowrap" :class="padClass">{{ t('dash_col_services') }}</th>
          <th @click="$emit('sort', 'incidents')" class="pl-3 pr-4 text-center cursor-pointer hover:text-noc-accent transition whitespace-nowrap" :class="[padClass, sortCol === 'incidents' ? 'text-noc-accent' : '']">
            <span class="inline-flex items-center gap-1">{{ t('dash_col_incidents') }}
              <svg v-if="sortCol === 'incidents'" class="w-3 h-3 text-noc-accent inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path :d="sortAsc ? 'm18 15-6-6-6 6' : 'm6 9 6 6 6-6'"/></svg>
              <svg v-else class="w-2.5 h-2.5 text-noc-muted opacity-50 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg>
            </span>
          </th>
        </tr>
      </thead>
      <tbody class="divide-y divide-noc-border bg-noc-surface font-mono">
        <tr
          v-for="s in servers"
          :key="s.id"
          @click="$emit('inspect-node', s.id)"
          class="hover:bg-noc-card-hover transition-colors cursor-pointer group"
        >
          <td class="pl-4 pr-3 whitespace-nowrap" :class="padClass">
            <div class="flex items-center gap-2">
              <span class="w-2 h-2 rounded-full shrink-0" :class="nodeDotClass(s)"></span>
              <span class="font-bold text-noc-text group-hover:text-noc-accent transition text-sm">{{ s.hostname }}</span>
              <span
                v-if="s.linked_endpoints && s.linked_endpoints.length"
                class="px-1.5 py-0.2 rounded text-[9.5px] font-bold border cursor-help"
                :class="linkedEpBadgeClass(s.linked_endpoints)"
                :title="formatLinkedEpTooltip(s.linked_endpoints)"
              >
                {{ s.linked_endpoints.length }} EP
              </span>
            </div>
          </td>

          <td class="px-3 text-center whitespace-nowrap" :class="padClass">
            <span
              v-if="s.is_maintenance"
              class="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-950/80 text-amber-300 border border-amber-600/60"
              :title="s.maintenance_reason ? `${t('status_maint')}: ${s.maintenance_reason}` : t('tooltip_node_maint')"
            >
              {{ t('status_maint').toUpperCase() }}
            </span>
            <span
              v-else
              class="px-2 py-0.5 rounded text-[10px] font-bold"
              :class="s.is_online ? 'bg-emerald-950/80 text-emerald-300 border border-emerald-700/60' : 'bg-rose-950/80 text-rose-300 border border-rose-700/60'"
            >
              {{ s.is_online ? t('online').toUpperCase() : t('offline').toUpperCase() }}
            </span>
          </td>

          <td class="px-3 text-center whitespace-nowrap" :class="padClass">
            <span
              v-if="s.environment !== 'non_production'"
              class="inline-flex items-center justify-center p-1 rounded bg-emerald-950/40 text-emerald-400 border border-emerald-700/50"
              :title="s.environment === 'production_standard' ? 'Production Standard' : 'Production Core'"
            >
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="9 12 11 14 15 10"/></svg>
            </span>
            <span
              v-else
              class="inline-flex items-center justify-center p-1 rounded bg-slate-900/60 text-slate-400 border border-slate-700/50"
              :title="t('env_non_prod')"
            >
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2v7.527a2 2 0 0 1-.211.896L4.72 20.55a1 1 0 0 0 .9 1.45h12.76a1 1 0 0 0 .9-1.45l-5.069-10.127A2 2 0 0 1 14 9.527V2"/><path d="M8.5 2h7"/><path d="M7 16h10"/></svg>
            </span>
          </td>

          <td class="px-3.5 whitespace-nowrap" :class="padClass">
            <div class="flex items-center gap-2">
              <span
                class="px-1.5 py-0.2 rounded text-[9px] font-bold border inline-flex items-center gap-1"
                :class="platformClass(s.platform_type)"
                :title="`Platform: ${s.platform_label || (s.platform_type || 'BAREMETAL').toUpperCase()}`"
              >
                <svg v-if="s.platform_type === 'lxc'" class="w-2.5 h-2.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>
                <svg v-else-if="s.platform_type === 'vm'" class="w-2.5 h-2.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><rect x="2" y="2" width="20" height="8" rx="2" ry="2"/><rect x="2" y="14" width="20" height="8" rx="2" ry="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/></svg>
                <svg v-else class="w-2.5 h-2.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
                <span>{{ s.platform_label || (s.platform_type || 'BAREMETAL').toUpperCase() }}</span>
              </span>

              <div class="flex items-center gap-1 group/ip">
                <span class="text-xs text-noc-sub font-mono">{{ s.ip_address }}</span>
                <button
                  type="button"
                  @click.stop="copyIp(s.ip_address, s.id, $event)"
                  class="text-noc-muted hover:text-noc-accent transition p-0.5 rounded cursor-pointer"
                  :title="copiedHostId === s.id ? t('dash_copied_ip') : t('dash_click_to_copy')"
                 :aria-label="copiedHostId === s.id ? t('dash_copied_ip') : t('dash_click_to_copy')">
                  <svg v-if="copiedHostId === s.id" class="w-3 h-3 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
                  <svg v-else class="w-3 h-3 opacity-60 group-hover/ip:opacity-100 transition" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>
                </button>
              </div>
            </div>
          </td>

          <td class="px-3.5 text-center whitespace-nowrap text-noc-sub text-xs font-mono" :class="padClass">
            {{ formatUptime(s.uptime_secs, locale) }}
          </td>

          <td v-for="m in meterCols(s)" :key="m.label" class="px-3.5 text-center whitespace-nowrap" :class="padClass">
            <div class="inline-flex items-center justify-center gap-2" :title="m.tooltip">
              <div class="meter-led-track">
                <span v-for="i in 10" :key="i" class="meter-led-seg" :class="i <= getMeterLitSegments(m.val) ? getMeterClass(m.val, m.warn, m.crit, m.danger) : ''"></span>
              </div>
              <strong class="font-mono text-xs min-w-[42px] text-left" :style="{ color: getMeterColor(m.val, m.warn, m.crit, m.danger) }">{{ (m.val || 0).toFixed(1) }}%</strong>
            </div>
          </td>

          <td class="px-3 text-center whitespace-nowrap font-mono text-xs font-bold" :class="padClass">
            <span v-if="!s.is_online || !s.services_total" class="text-noc-muted">-</span>
            <span v-else>
              <span :class="s.services_up < s.services_total ? 'text-amber-400' : 'text-emerald-400'">{{ s.services_up }}</span><span class="text-noc-muted">/</span><span class="text-emerald-400">{{ s.services_total }}</span>
            </span>
          </td>

          <td class="pl-3 pr-4 text-center whitespace-nowrap" :class="padClass">
            <span v-if="!s.is_online && (!s.active_problems_count || s.active_problems_count === 0) && (!s.ignored_count || s.ignored_count === 0)" class="text-noc-muted">-</span>
            <span v-else-if="s.is_online && (!s.active_problems_count || s.active_problems_count === 0) && (!s.ignored_count || s.ignored_count === 0)" class="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-950/80 text-emerald-300 border border-emerald-700/60 uppercase">
              {{ t('status_clear').toUpperCase() }}
            </span>
            <div v-else class="inline-flex items-center justify-center gap-1 flex-wrap">
              <template v-for="b in incidentBadges(s)" :key="b.key">
                <span v-if="b.count > 0" class="px-1.5 py-0.2 rounded text-[10.5px] font-bold border shadow-sm" :class="b.cls" :title="b.title">
                  {{ b.count }}
                </span>
              </template>
            </div>
          </td>
        </tr>

        <tr v-if="servers.length === 0">
          <td colspan="10" class="py-12 px-4 text-center text-noc-muted font-mono text-xs">
            <div class="flex flex-col items-center justify-center gap-1.5">
              <svg class="w-8 h-8 text-noc-muted mb-1" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect width="20" height="8" x="2" y="2" rx="2" ry="2"/><rect width="20" height="8" x="2" y="14" rx="2" ry="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/></svg>
              <div class="font-bold text-noc-text">{{ t('assets_empty_title') }}</div>
              <div class="text-noc-muted max-w-sm">{{ t('dash_assets_empty') }}</div>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useI18n } from '../../i18n'
import { formatUptime, formatBytes, getMeterLitSegments, getMeterClass, getMeterColor } from '../../utils/formatters'
import { useThresholds } from '../../utils/useThresholds'
import { copyToClipboard } from '../../utils/clipboard'

const props = defineProps({
  servers: { type: Array, default: () => [] },
  tableDensity: { type: String, default: 'standard' },
  sortCol: { type: String, default: 'id' },
  sortAsc: { type: Boolean, default: true }
})

defineEmits(['inspect-node', 'sort'])

const { t, locale } = useI18n()
const { thresholds, loadThresholds } = useThresholds()
onMounted(() => { loadThresholds() })
const copiedHostId = ref(null)
const padClass = computed(() => (props.tableDensity === 'compact' ? 'py-1.5' : 'py-2.5'))

async function copyIp(ip, id, e) {
  if (e) e.stopPropagation()
  if (!ip) return
  if (await copyToClipboard(ip)) {
    copiedHostId.value = id
    setTimeout(() => { if (copiedHostId.value === id) copiedHostId.value = null }, 1500)
  }
}

function nodeDotClass(s) {
  if (!s.is_online) return 'bg-rose-500'
  if (s.is_maintenance) return 'bg-amber-400'
  if ((s.high_count || s.danger_count || 0) > 0) return 'bg-rose-400'
  if ((s.average_count || s.critical_count || 0) > 0) return 'bg-orange-400'
  if ((s.warning_count || 0) > 0) return 'bg-amber-400'
  return 'bg-emerald-400'
}

function platformClass(pt) {
  if (pt === 'lxc') return 'bg-cyan-950/80 text-cyan-300 border-cyan-700/60'
  if (pt === 'vm') return 'bg-purple-950/80 text-purple-300 border-purple-700/60'
  return 'bg-emerald-950/80 text-emerald-300 border-emerald-700/60'
}

function formatRamTooltip(s) {
  const ramPct = (s.mem_pct || 0).toFixed(1)
  const ramDetail = s.mem_total > 0 ? ` (${formatBytes(s.mem_used)} / ${formatBytes(s.mem_total)})` : ''
  let swapLine = 'Swap: Not configured'
  if (s.swap_total > 0) {
    const swapPct = (((s.swap_used || 0) / s.swap_total) * 100).toFixed(1)
    swapLine = `Swap: ${swapPct}% (${formatBytes(s.swap_used || 0)} / ${formatBytes(s.swap_total)})`
  }
  return `RAM: ${ramPct}%${ramDetail}\n${swapLine}`
}

function meterCols(s) {
  const th = thresholds.value
  return [
    { label: 'CPU', val: s.cpu, warn: th.cpu_warn, crit: th.cpu_average, danger: th.cpu_high ?? th.cpu_danger, tooltip: `CPU: ${(s.cpu || 0).toFixed(1)}%` },
    { label: 'RAM', val: s.mem_pct, warn: th.ram_warn, crit: th.ram_average, danger: th.ram_high ?? th.ram_danger, tooltip: formatRamTooltip(s) },
    { label: 'Storage', val: s.disk_pct, warn: th.disk_warn, crit: th.disk_average, danger: th.disk_high ?? th.disk_danger, tooltip: `Storage: ${(s.disk_pct || 0).toFixed(1)}%` }
  ]
}

function incidentBadges(s) {
  return [
    { key: 'high', count: s.high_count ?? s.danger_count ?? 0, cls: 'bg-rose-950 text-rose-300 border-rose-700', title: s.high_msgs || s.danger_msgs || t('sev_high') },
    { key: 'average', count: s.average_count ?? s.critical_count ?? 0, cls: 'bg-orange-950 text-orange-300 border-orange-700', title: s.average_msgs || s.critical_msgs || t('sev_average') },
    { key: 'warning', count: s.warning_count ?? 0, cls: 'bg-amber-950 text-amber-300 border-amber-700', title: s.warning_msgs || t('sev_warning') },
    { key: 'ignored', count: s.ignored_count ?? 0, cls: 'bg-slate-900 text-slate-400 border-slate-700', title: s.ignored_msgs || t('sev_ignored') }
  ]
}

function linkedEpBadgeClass(eps) {
  if (eps.some(e => e.status === 'down')) return 'bg-rose-950/80 text-rose-300 border-rose-700/70'
  if (eps.some(e => e.status === 'degraded')) return 'bg-amber-950/80 text-amber-300 border-amber-700/70'
  return 'bg-emerald-950/60 text-emerald-300 border-emerald-700/50'
}

function formatLinkedEpTooltip(eps) {
  return eps.map(e => `${e.name} (${String(e.probe_type || '').toUpperCase()}): ${String(e.status || 'unknown').toUpperCase()}${e.last_latency_ms !== null ? ` · ${e.last_latency_ms}ms` : ''}`).join('\n')
}
</script>
