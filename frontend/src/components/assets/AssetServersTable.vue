<template>
  <div class="overflow-x-auto custom-scrollbar">
    <table class="w-full text-left text-xs font-mono border-collapse">
      <thead>
        <tr class="bg-noc-surface/90 border-b border-cyan-500/20 text-gray-400 font-bold tracking-wider select-none">
          <th v-if="isColVisible('status')" class="py-2 px-2 w-14 text-center">{{ t('col_status') }}</th>
          <th v-if="isColVisible('hostname')" @click="$emit('sort', 'hostname')" class="py-2 px-2.5 min-w-[150px] cursor-pointer hover:text-cyan-300 transition select-none">
            <span class="inline-flex items-center gap-1">{{ t('col_server') }} <svg class="w-2.5 h-2.5 text-gray-500 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg></span>
          </th>
          <th v-if="isColVisible('ip')" class="py-2 px-2 min-w-[110px]">{{ t('col_ip') }}</th>
          <th v-if="isColVisible('platform')" @click="$emit('sort', 'platform_label')" class="py-2 px-2 min-w-[145px] cursor-pointer hover:text-cyan-300 transition select-none">
            <span class="inline-flex items-center gap-1">{{ t('col_platform') }} <svg class="w-2.5 h-2.5 text-gray-500 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg></span>
          </th>
          <th v-if="isColVisible('os')" @click="$emit('sort', 'os_label')" class="py-2 px-2 min-w-[125px] cursor-pointer hover:text-cyan-300 transition select-none">
            <span class="inline-flex items-center gap-1">{{ t('col_os') }} <svg class="w-2.5 h-2.5 text-gray-500 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg></span>
          </th>
          <th v-if="isColVisible('cpu')" @click="$emit('sort', 'cpu')" class="py-2 px-2 min-w-[95px] cursor-pointer hover:text-cyan-300 transition select-none">
            <span class="inline-flex items-center gap-1">{{ t('col_cpu') }} <svg class="w-2.5 h-2.5 text-gray-500 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg></span>
          </th>
          <th v-if="isColVisible('memory')" @click="$emit('sort', 'mem_pct')" class="py-2 px-2 min-w-[110px] cursor-pointer hover:text-cyan-300 transition select-none">
            <span class="inline-flex items-center gap-1">{{ t('col_memory') }} <svg class="w-2.5 h-2.5 text-gray-500 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg></span>
          </th>
          <th v-if="isColVisible('storage')" @click="$emit('sort', 'disk_pct')" class="py-2 px-2 min-w-[85px] cursor-pointer hover:text-cyan-300 transition select-none">
            <span class="inline-flex items-center gap-1">{{ t('col_storage') }} <svg class="w-2.5 h-2.5 text-gray-500 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg></span>
          </th>
          <th v-if="isColVisible('services')" class="py-2 px-2 text-center whitespace-nowrap">{{ t('dash_col_services') }}</th>
          <th v-if="isColVisible('incidents')" @click="$emit('sort', 'active_problems_count')" class="py-2 px-2 text-center cursor-pointer hover:text-cyan-300 transition select-none whitespace-nowrap">
            <span class="inline-flex items-center gap-1">{{ t('dash_col_incidents') }} <svg class="w-2.5 h-2.5 text-gray-500 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg></span>
          </th>
          <th v-if="isColVisible('uptime')" @click="$emit('sort', 'uptime')" class="py-2 px-2 min-w-[75px] cursor-pointer hover:text-cyan-300 transition select-none">
            <span class="inline-flex items-center gap-1">{{ t('col_uptime') }} <svg class="w-2.5 h-2.5 text-gray-500 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg></span>
          </th>
          <th v-if="isColVisible('last_seen')" @click="$emit('sort', 'last_seen')" class="py-2 px-2 min-w-[80px] cursor-pointer hover:text-cyan-300 transition select-none">
            <span class="inline-flex items-center gap-1">{{ t('col_last_seen') }} <svg class="w-2.5 h-2.5 text-gray-500 inline" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg></span>
          </th>
          <th v-if="isColVisible('actions')" class="py-2 px-2.5 text-right w-32 min-w-[125px]">{{ t('col_actions') }}</th>
        </tr>
      </thead>
      <tbody class="divide-y divide-gray-800/40 bg-noc-surface/40">
        <tr v-for="s in servers" :key="s.id" class="hover:bg-cyan-950/20 transition-colors group">
          <td v-if="isColVisible('status')" class="py-2 px-2 text-center whitespace-nowrap">
            <span
              v-if="s.is_maintenance"
              class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-bold bg-amber-950/80 text-amber-300 border border-amber-600/60"
              :title="s.maintenance_reason ? `${t('status_maint')}: ${s.maintenance_reason}` : t('tooltip_node_maint')"
            >
              <span class="w-1.5 h-1.5 rounded-full bg-amber-400"></span>MAINT
            </span>
            <span
              v-else-if="s.is_online"
              class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-bold"
              :class="liveBadgeClass(s)"
              :title="t('tooltip_node_online')"
            >
              <span class="w-1.5 h-1.5 rounded-full" :class="liveDotClass(s)"></span>ONLINE
            </span>
            <span v-else class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-bold bg-rose-950/80 text-rose-300 border border-rose-700/60" :title="t('tooltip_node_offline')">
              <span class="w-1.5 h-1.5 rounded-full bg-rose-500"></span>OFFLINE
            </span>
          </td>

          <td v-if="isColVisible('hostname')" class="py-2 px-2.5 whitespace-nowrap">
            <div class="flex items-center gap-1.5">
              <span class="font-bold text-gray-100 group-hover:text-cyan-300 transition text-sm">{{ s.hostname }}</span>
              <span
                class="inline-flex items-center justify-center p-0.5 rounded border"
                :class="s.environment !== 'non_production' ? 'bg-emerald-950/40 text-emerald-400 border-emerald-700/50' : 'bg-slate-900/60 text-slate-400 border-slate-700/50'"
                :title="s.environment === 'production_standard' ? 'Production Standard' : (s.environment === 'non_production' ? 'Non-Production' : 'Production Core')"
              >
                <svg v-if="s.environment !== 'non_production'" class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="9 12 11 14 15 10"/></svg>
                <svg v-else class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3"><path d="M10 2v7.527a2 2 0 0 1-.211.896L4.72 20.55a1 1 0 0 0 .9 1.45h12.76a1 1 0 0 0 .9-1.45l-5.069-10.127A2 2 0 0 1 14 9.527V2"/><path d="M8.5 2h7"/><path d="M7 16h10"/></svg>
              </span>
            </div>
            <div class="text-xs text-gray-500 flex items-center gap-1.5 mt-0.5">
              <span class="inline-flex items-center gap-1">
                <svg class="w-3 h-3 text-gray-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/></svg>
                <span>{{ s.group_name || t('flt_ungrouped') }}</span>
              </span>
            </div>
          </td>

          <td v-if="isColVisible('ip')" class="py-2 px-2 whitespace-nowrap">
            <div class="inline-flex items-center gap-1.5">
              <span class="text-cyan-300 font-semibold text-xs cursor-help hover:text-cyan-200" :title="s.ip_address || '-'">{{ s.ip_address || '-' }}</span>
              <button
                v-if="s.ip_address"
                type="button"
                @click.stop="copyIp(s.ip_address, s.id)"
                class="p-0.5 rounded text-gray-500 hover:text-cyan-300 hover:bg-noc-void transition cursor-pointer"
                :title="copiedHostId === s.id ? 'Copied!' : 'Copy IP'"
                :aria-label="copiedHostId === s.id ? 'Copied IP' : 'Copy IP'"
              >
                <svg v-if="copiedHostId === s.id" class="w-3 h-3 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
                <svg v-else class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
              </button>
            </div>
            <div v-if="s.net_iface" class="text-[11px] text-gray-500 font-mono">{{ s.net_iface }}</div>
          </td>

          <td v-if="isColVisible('platform')" class="py-2 px-2 whitespace-nowrap text-gray-300 text-xs">
            <div class="cursor-help" :title="`${s.platform_label || s.platform_type || 'Unknown'} - ${s.hardware_model || s.arch || ''}`">
              <span class="px-1.5 py-0.5 rounded text-[10px] font-bold border inline-flex items-center gap-1" :class="platformBadgeClass(s.platform_type)">
                <span>{{ s.platform_type === 'lxc' ? 'LXC' : (s.platform_type === 'baremetal' ? 'BAREMETAL' : (s.platform_short || (s.platform_type === 'vm' ? 'VM' : 'AUTO'))) }}</span>
              </span>
              <div v-if="s.hardware_model || s.arch" class="text-gray-400 text-[11px] truncate max-w-[190px] mt-0.5 font-mono" :title="s.hardware_model || s.arch">{{ s.hardware_model || s.arch }}</div>
            </div>
          </td>

          <td v-if="isColVisible('os')" class="py-2 px-2 whitespace-nowrap text-gray-300 text-xs">
            <div class="text-gray-200 font-medium">{{ s.os_label || '-' }}</div>
            <div v-if="s.kernel" class="text-gray-500 text-[11px] truncate max-w-[125px] cursor-help hover:text-cyan-300 transition" :title="s.kernel">{{ s.kernel }}</div>
          </td>

          <td v-if="isColVisible('cpu')" class="py-2 px-2 whitespace-nowrap">
            <div class="flex items-center justify-between text-xs mb-1">
              <span :class="getUsageToneClass(s.cpu, thresholds.cpu_warn, thresholds.cpu_average)">{{ (s.cpu || 0).toFixed(1) }}%</span>
              <span class="text-gray-500 text-[11px]">L {{ (s.load1 || 0).toFixed(2) }}</span>
            </div>
            <div class="cyber-bar-track"><div :class="getBarFillClass(s.cpu, 'cyber-bar-fill-cyan', thresholds.cpu_warn, thresholds.cpu_average)" :style="{ width: `${Math.min(s.cpu || 0, 100)}%` }"></div></div>
          </td>

          <td v-if="isColVisible('memory')" class="py-2 px-2 whitespace-nowrap">
            <div class="flex items-center justify-between text-xs mb-1">
              <span :class="getUsageToneClass(s.mem_pct, thresholds.ram_warn, thresholds.ram_average)">{{ (s.mem_pct || 0).toFixed(1) }}%</span>
              <span class="text-gray-400 text-[11px]">{{ formatBytes(s.mem_used) }}</span>
            </div>
            <div class="cyber-bar-track"><div :class="getBarFillClass(s.mem_pct, 'cyber-bar-fill-emerald', thresholds.ram_warn, thresholds.ram_average)" :style="{ width: `${Math.min(s.mem_pct || 0, 100)}%` }"></div></div>
          </td>

          <td v-if="isColVisible('storage')" class="py-2 px-2 whitespace-nowrap">
            <div class="text-xs text-gray-300 mb-1">
              <span :class="getUsageToneClass(s.disk_pct, thresholds.disk_warn, thresholds.disk_average)">{{ s.disk_pct || 0 }}%</span>
              <span class="text-gray-500 ml-1 text-[11px]">/root</span>
            </div>
            <div class="cyber-bar-track"><div :class="getBarFillClass(s.disk_pct, 'cyber-bar-fill-cyan', thresholds.disk_warn, thresholds.disk_average)" :style="{ width: `${Math.min(100, Math.max(0, s.disk_pct || 0))}%` }"></div></div>
          </td>

          <td v-if="isColVisible('services')" class="py-2 px-2 text-center whitespace-nowrap font-mono text-xs font-bold">
            <span v-if="!s.is_online || !s.services_total" class="text-noc-muted">-</span>
            <span v-else>
              <span :class="s.services_up < s.services_total ? 'text-amber-400' : 'text-emerald-400'">{{ s.services_up }}</span><span class="text-noc-muted">/</span><span class="text-emerald-400">{{ s.services_total }}</span>
            </span>
          </td>

          <td v-if="isColVisible('incidents')" class="py-2 px-2 text-center whitespace-nowrap">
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

          <td v-if="isColVisible('uptime')" class="py-2 px-2 whitespace-nowrap text-gray-300 text-xs">{{ formatUptime(s.uptime_secs) }}</td>
          <td v-if="isColVisible('last_seen')" class="py-2 px-2 whitespace-nowrap text-gray-400 text-xs"><div>{{ formatRelativeTime(s.last_seen) }}</div></td>

          <td v-if="isColVisible('actions')" class="py-2 px-2.5 whitespace-nowrap text-right" @click.stop>
            <div class="inline-flex items-center gap-1 noc-action-dropdown-container relative">
              <div v-if="hasDropdownActions" class="relative inline-block text-left">
                <button
                  type="button"
                  @click.stop="$emit('toggle-dropdown', s, $event)"
                  class="w-[26px] h-[26px] min-w-[26px] p-0 inline-flex items-center justify-center rounded transition cursor-pointer border select-none"
                  :class="activeDropdownId === s.id ? 'bg-cyan-950 text-cyan-300 border-cyan-500/60' : 'bg-noc-card hover:bg-cyan-950/60 text-cyan-300 border-gray-700 hover:border-cyan-500'"
                  :title="t('btn_more') || 'Actions'"
                  aria-label="Actions"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
                </button>
              </div>
              <template v-else>
                <button
                  @click="$emit('open-workspace', s.id, 'overview')"
                  class="w-[26px] h-[26px] min-w-[26px] p-0 flex items-center justify-center rounded bg-cyan-950/80 hover:bg-cyan-700 text-cyan-300 hover:text-white border border-cyan-500/50 transition cursor-pointer"
                  :title="t('tooltip_view')"
                  :aria-label="t('btn_view') || 'View'"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>
                </button>
                <button
                  v-if="!isViewer && permissions.can_probing !== false"
                  @click="$emit('probe-node', s.id)"
                  :disabled="probingServerId === s.id"
                  class="w-[26px] h-[26px] min-w-[26px] p-0 flex items-center justify-center rounded bg-noc-card hover:bg-emerald-950 text-emerald-400 hover:text-emerald-300 border border-cyan-800/40 transition cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed"
                  :title="probingServerId === s.id ? 'Syncing telemetry...' : t('tooltip_sync')"
                 :aria-label="probingServerId === s.id ? 'Syncing telemetry...' : t('tooltip_sync')">
                  <svg class="w-3.5 h-3.5" :class="{ 'animate-spin text-cyan-300': probingServerId === s.id }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 21h5v-5"/></svg>
                </button>
              </template>
            </div>
          </td>
        </tr>

        <tr v-if="totalFiltered === 0">
          <td :colspan="visibleColumnsCount" class="py-14 px-4 text-center">
            <div class="flex flex-col items-center justify-center gap-2">
              <svg class="w-8 h-8 text-gray-600 mb-1" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect width="20" height="8" x="2" y="2" rx="2" ry="2"/><rect width="20" height="8" x="2" y="14" rx="2" ry="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/></svg>
              <div class="text-sm font-bold text-gray-200 font-mono tracking-wider uppercase">{{ t('assets_empty_title') }}</div>
              <div class="text-xs text-gray-400 font-mono max-w-md">{{ t('assets_empty_desc') }}</div>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useI18n } from '../../i18n'
import { formatBytes, formatUptime, formatRelativeTime, getUsageToneClass, getBarFillClass } from '../../utils/formatters'
import { useThresholds } from '../../utils/useThresholds'
import { copyToClipboard } from '../../utils/clipboard'

const { thresholds, loadThresholds } = useThresholds()
onMounted(() => { loadThresholds() })
const copiedHostId = ref(null)

async function copyIp(ip, id) {
  if (!ip) return
  if (await copyToClipboard(ip)) {
    copiedHostId.value = id
    setTimeout(() => { if (copiedHostId.value === id) copiedHostId.value = null }, 1500)
  }
}

function incidentBadges(s) {
  return [
    { key: 'high', count: s.high_count ?? s.danger_count ?? 0, cls: 'bg-rose-950 text-rose-300 border-rose-700', title: s.high_msgs || s.danger_msgs || t('sev_high') },
    { key: 'average', count: s.average_count ?? s.critical_count ?? 0, cls: 'bg-orange-950 text-orange-300 border-orange-700', title: s.average_msgs || s.critical_msgs || t('sev_average') },
    { key: 'warning', count: s.warning_count ?? 0, cls: 'bg-amber-950 text-amber-300 border-amber-700', title: s.warning_msgs || t('sev_warning') },
    { key: 'info', count: s.info_count ?? 0, cls: 'bg-blue-950 text-blue-300 border-blue-700', title: s.info_msgs || t('sev_info') },
    { key: 'ignored', count: s.ignored_count ?? 0, cls: 'bg-slate-800 text-slate-300 border-slate-600', title: t('inc_filter_ignored') },
  ]
}

defineProps({
  servers: { type: Array, default: () => [] },
  totalFiltered: { type: Number, default: 0 },
  isColVisible: { type: Function, required: true },
  visibleColumnsCount: { type: Number, default: 11 },
  isViewer: { type: Boolean, default: false },
  permissions: { type: Object, default: () => ({}) },
  probingServerId: { type: Number, default: null },
  hasDropdownActions: { type: Boolean, default: false },
  activeDropdownId: { type: Number, default: null }
})

defineEmits(['sort', 'open-workspace', 'probe-node', 'toggle-dropdown'])

const { t } = useI18n()

function liveBadgeClass(s) {
  if ((s.high_count || s.danger_count || 0) > 0) return 'bg-rose-950/80 text-rose-300 border border-rose-700/60'
  if ((s.average_count || s.critical_count || 0) > 0) return 'bg-orange-950/80 text-orange-300 border border-orange-700/60'
  if ((s.warning_count || 0) > 0) return 'bg-amber-950/80 text-amber-300 border border-amber-700/60'
  return 'bg-emerald-950/80 text-emerald-300 border border-emerald-700/60'
}

function liveDotClass(s) {
  if ((s.high_count || s.danger_count || 0) > 0) return 'bg-rose-400'
  if ((s.average_count || s.critical_count || 0) > 0) return 'bg-orange-400'
  if ((s.warning_count || 0) > 0) return 'bg-amber-400'
  return 'bg-emerald-400'
}

function platformBadgeClass(pt) {
  if (pt === 'lxc') return 'bg-cyan-950/80 text-cyan-300 border-cyan-700/60'
  if (pt === 'baremetal') return 'bg-emerald-950/80 text-emerald-300 border-emerald-700/60'
  if (pt === 'vm') return 'bg-purple-950/80 text-purple-300 border-purple-700/60'
  return 'bg-gray-900 text-gray-300 border-gray-700'
}
</script>
