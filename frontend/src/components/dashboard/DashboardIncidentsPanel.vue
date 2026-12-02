<template>
  <div id="dash-problems-card" class="hud-tactical-card rounded-xl overflow-hidden shadow-lg">
    <span class="hud-corner-tr"></span>
    <span class="hud-corner-bl"></span>

    <div class="bg-noc-card border-b border-cyan-500/20 px-4 py-2.5 flex items-center justify-between flex-wrap gap-2">
      <div class="flex items-center gap-2.5 font-mono">
        <span class="w-2.5 h-2.5 rounded-full shrink-0" :class="incidentDotClass"></span>
        <h3 class="text-xs font-bold text-gray-100 tracking-wider uppercase">
          {{ t('dash_recent_incidents') }}
        </h3>
        <span class="px-2 py-0.2 rounded text-[11px] font-bold" :class="incidentBadgeClass">
          {{ activeProblems.length > 0 ? t('dash_recent_incidents_badge', { count: activeProblems.length }) : (serverCount === 0 ? t('nav_status_no_nodes') : t('nav_status_all_secure')) }}
        </span>
      </div>

      <button
        @click="$emit('nav', 'incidents')"
        class="text-xs text-cyan-400 hover:text-cyan-300 transition font-mono flex items-center gap-1.5 cursor-pointer font-semibold"
      >
        <span>{{ t('dash_full_history') }}</span>
      </button>
    </div>

    <div
      v-if="activeProblems.length === 0"
      class="p-6 text-center text-xs font-mono flex items-center justify-center gap-2.5 bg-noc-surface/50"
    >
      <span
        class="w-4 h-4 rounded-full flex items-center justify-center text-xs font-bold"
        :class="serverCount === 0 ? 'bg-gray-800 text-gray-400' : 'bg-emerald-950 text-emerald-400 border border-emerald-700/60'"
      >
        <svg v-if="serverCount > 0" class="w-2.5 h-2.5 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="20 6 9 17 4 12"/>
        </svg>
        <span v-else class="text-[10px] text-gray-400">○</span>
      </span>
      <span class="text-gray-300">
        {{ serverCount === 0 ? t('dash_incidents_empty_no_servers') : t('dash_incidents_empty', { count: serverCount }) }}
      </span>
    </div>

    <div v-else class="overflow-x-auto">
      <table class="w-full text-left text-xs font-mono border-collapse">
        <thead>
          <tr class="border-b border-cyan-500/20 text-gray-400 bg-noc-surface/80 font-bold tracking-wider select-none">
            <th class="py-2 pl-4 pr-3 w-28">{{ t('dash_col_time') }}</th>
            <th class="py-2 px-3 w-48">{{ t('dash_col_server') }}</th>
            <th class="py-2 px-3 w-28 text-center">{{ t('dash_col_severity') }}</th>
            <th class="py-2 px-3">{{ t('dash_col_description') }}</th>
            <th class="py-2 px-3 w-28 text-right">{{ t('dash_col_duration') }}</th>
            <th class="py-2 pl-2 pr-4 w-9 text-center"></th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/40 bg-noc-surface/40">
          <tr
            v-for="prob in activeProblems"
            :key="prob.id"
            @click="$emit('open-detail', prob)"
            class="hover:bg-cyan-950/30 transition-colors group cursor-pointer"
            :title="`Open details for ${prob.hostname}`"
          >
            <td
              class="py-2 pl-4 pr-3 text-gray-400 whitespace-nowrap cursor-help hover:text-cyan-300 transition"
              :title="formatFullTime(prob.started_at)"
            >
              {{ formatIncidentTime(prob.started_at) }}
            </td>

            <td class="py-2 px-3 whitespace-nowrap">
              <div class="flex items-center gap-2">
                <span class="w-2 h-2 rounded-full shrink-0" :class="sevDotClass(prob.severity)"></span>
                <span class="font-bold text-gray-100 group-hover:text-cyan-300 transition">{{ prob.hostname }}</span>
                <span
                  v-if="prob.group_name"
                  class="px-1.5 py-0.2 rounded text-[9px] font-bold bg-slate-800/80 text-slate-300 border border-slate-700/60 uppercase"
                >
                  {{ prob.group_name }}
                </span>
              </div>
            </td>

            <td class="py-2 px-2.5 text-center whitespace-nowrap">
              <div class="inline-flex flex-col items-center gap-1">
                <span class="px-2 py-0.5 rounded text-[10.5px] font-bold border uppercase" :class="sevBadgeClass(prob.severity)">
                  {{ t(sevLabelKey(prob.severity)).toUpperCase() }}
                </span>
                <div v-if="prob.acknowledged_by || prob.is_ignored" class="inline-flex items-center justify-center gap-1">
                  <span
                    v-if="prob.acknowledged_by"
                    class="text-[9px] px-1.5 py-0.2 rounded font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 flex items-center gap-0.5 shadow-sm"
                    :title="t('dash_acked_by', { user: prob.acknowledged_by })"
                  >
                    <svg class="w-2.5 h-2.5 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
                    <span>{{ t('dash_badge_handled') }}</span>
                  </span>
                  <span
                    v-if="prob.is_ignored"
                    class="text-[9px] px-1.5 py-0.2 rounded font-bold bg-slate-800 text-slate-400 border border-slate-700 flex items-center gap-1"
                    :title="prob.ignored_reason || t('sev_ignored')"
                  >
                    <svg class="w-2.5 h-2.5 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><line x1="2" y1="2" x2="22" y2="22"/></svg>
                    <span>{{ t('sev_ignored') }}</span>
                  </span>
                </div>
              </div>
            </td>

            <td class="py-2 px-3 text-gray-200 font-medium leading-snug whitespace-nowrap overflow-hidden text-ellipsis max-w-md xl:max-w-xl" :title="formatIncidentTip(prob, locale) || formatIncidentMessage(prob, locale)">
              <span>{{ formatIncidentMessage(prob, locale) }}</span>
            </td>

            <td class="py-2 px-3 text-right whitespace-nowrap text-gray-300">
              <span class="px-2 py-0.5 rounded bg-gray-900 border border-gray-700/80 font-bold text-[10.5px]">
                {{ formatIncidentDuration(prob.started_at, locale) }}
              </span>
            </td>

            <td class="py-2 pl-2 pr-4 text-center text-gray-500 group-hover:text-cyan-400 transition">
              <svg class="w-3.5 h-3.5 mx-auto opacity-40 group-hover:opacity-100 group-hover:translate-x-0.5 transition" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="9 18 15 12 9 6"/>
              </svg>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from '../../i18n'
import { formatIncidentMessage, formatIncidentTip, formatIncidentTime, formatIncidentDuration } from '../../utils/formatters'

defineProps({
  activeProblems: { type: Array, default: () => [] },
  serverCount: { type: Number, default: 0 },
  incidentDotClass: { type: String, default: '' },
  incidentBadgeClass: { type: String, default: '' }
})

defineEmits(['nav', 'open-detail'])

const { t, locale } = useI18n()

function sevDotClass(sev) {
  if (sev === 'danger') return 'bg-rose-400 radar-critical'
  if (sev === 'critical' || sev === 'average') return 'bg-orange-400 radar-critical'
  if (sev === 'warning') return 'bg-amber-400 radar-warning'
  return 'bg-cyan-400'
}

function sevBadgeClass(sev) {
  if (sev === 'danger') return 'bg-rose-950 text-rose-300 border-rose-700/80 shadow-[0_0_6px_rgba(244,63,94,0.3)] radar-critical'
  if (sev === 'critical' || sev === 'average') return 'bg-orange-950 text-orange-300 border-orange-700/80 shadow-[0_0_6px_rgba(249,115,22,0.3)] radar-critical'
  if (sev === 'warning') return 'bg-amber-950 text-amber-300 border-amber-700/80 shadow-[0_0_6px_rgba(245,158,11,0.3)] radar-warning'
  return 'bg-cyan-950 text-cyan-300 border-cyan-700/80'
}

function sevLabelKey(sev) {
  if (sev === 'danger') return 'sev_danger'
  if (sev === 'critical' || sev === 'average') return 'sev_critical'
  if (sev === 'warning') return 'sev_warning'
  return 'sev_info'
}

function formatFullTime(isoStr) {
  if (!isoStr) return '-'
  try {
    return new Date(isoStr).toLocaleString()
  } catch {
    return isoStr
  }
}
</script>
