<template>
  <div class="noc-panel rounded-xl p-4 flex flex-col min-h-[420px] bg-noc-void/40 border border-noc-border">
    <div v-if="!problem" class="flex-1 flex flex-col items-center justify-center text-center py-14 px-4 text-noc-muted text-xs">
      <svg class="w-10 h-10 mb-3 text-emerald-400/70" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>
      </svg>
      <p class="font-semibold text-noc-sub">{{ totalCount === 0 ? 'No Active Incidents' : 'No Incident Selected' }}</p>
      <p class="mt-1 max-w-xs">{{ totalCount === 0 ? (t('inc_empty_active') || 'No active incidents detected.') : 'Select an incident from the left list to inspect root cause, recommended mitigation, and run actions.' }}</p>
    </div>

    <template v-else>
      <!-- Header & Direct Triage Actions -->
      <div class="flex flex-wrap items-start justify-between gap-3 pb-3.5 border-b border-noc-border">
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2">
            <span class="px-2 py-0.5 rounded text-[10px] font-extrabold uppercase border" :class="severityBadgeClass(problem.severity)">
              {{ problem.severity === 'danger' ? 'high' : (problem.severity === 'critical' ? 'average' : problem.severity) }}
            </span>
            <h4 class="text-sm font-bold text-noc-text truncate">
              {{ problem.hostname || problem.probe_name || (problem.server_id ? `Server #${problem.server_id}` : 'Endpoint') }}
            </h4>
            <span v-if="problem.acknowledged_by" class="text-[10px] px-1.5 py-0.5 rounded font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
              {{ t('dash_badge_handled') }}
            </span>
            <span v-if="problem.is_ignored" class="text-[10px] px-1.5 py-0.5 rounded font-bold bg-gray-700/50 text-gray-300 border border-gray-600">
              {{ t('inc_filter_ignored') }}
            </span>
          </div>
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-mono text-noc-muted mt-1.5">
            <span>Triggered: <strong class="text-noc-sub">{{ formatIncidentTime(problem.started_at || problem.created_at) }}</strong></span>
            <span>·</span>
            <span>Duration: <strong class="text-noc-sub">{{ formatIncidentDuration(problem.started_at || problem.created_at, locale) }}</strong></span>
            <template v-if="problem.group_name">
              <span>·</span>
              <span>Group: <strong class="text-noc-sub">{{ problem.group_name }}</strong></span>
            </template>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-1.5 shrink-0 text-xs">
          <button
            type="button"
            @click="$emit('open-detail', problem)"
            class="px-2.5 py-1.5 rounded-md bg-cyan-950/60 hover:bg-cyan-900/70 text-cyan-300 border border-cyan-700/60 font-semibold transition cursor-pointer flex items-center gap-1.5"
            title="Open full incident analysis & AI diagnostics"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <span>Full Analysis</span>
          </button>
        </div>
      </div>

      <!-- Event Description -->
      <div class="mt-3.5 p-3 rounded-lg bg-noc-surface border border-noc-border space-y-1.5">
        <div class="text-[10px] font-bold uppercase tracking-wider text-noc-muted">{{ t('inc_col_event') }}</div>
        <div class="text-xs font-medium text-noc-text leading-relaxed">{{ formatIncidentMessage(problem, locale) }}</div>
      </div>

      <!-- Recommended Mitigation / Solution -->
      <div class="mt-3 p-3 rounded-lg bg-noc-surface border border-noc-border space-y-1.5 flex-1">
        <div class="text-[10px] font-bold uppercase tracking-wider text-noc-muted">{{ t('inc_col_solution') }}</div>
        <div class="text-xs font-mono text-noc-sub leading-relaxed whitespace-pre-wrap">{{ formatIncidentTip(problem, locale) || 'No automated recommendation available. Inspect host logs or terminal.' }}</div>

        <div v-if="problem.auto_fix_status && !['skipped', 'succeeded'].includes(problem.auto_fix_status)" class="mt-2 pt-2 border-t border-noc-border/60 flex items-center gap-2 text-[11px] font-mono">
          <span class="px-1.5 py-0.5 rounded font-bold border uppercase" :class="autoFixBadgeClass(problem.auto_fix_status)">Auto-Fix: {{ problem.auto_fix_status }}</span>
          <span v-if="problem.auto_fix_meta?.reason" class="text-noc-muted">{{ problem.auto_fix_meta.reason }}</span>
        </div>
      </div>

      <!-- Operator Action Bar -->
      <div
        v-if="canOperate || problem.server_id || problem.probe_id || problem.network_device_id"
        class="mt-3.5 pt-3 border-t border-noc-border flex flex-wrap items-center justify-between gap-2 text-xs"
      >
        <div class="flex flex-wrap items-center gap-2">
          <template v-if="canOperate">
            <button
              v-if="!problem.acknowledged_by"
              type="button"
              @click="$emit('ack', problem.id)"
              class="px-3 py-1.5 rounded-md bg-emerald-950/50 hover:bg-emerald-900/70 text-emerald-300 border border-emerald-700/60 font-semibold transition cursor-pointer flex items-center gap-1.5"
            >
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
              <span>{{ t('inc_btn_ack') }}</span>
            </button>
            <span v-else class="px-3 py-1.5 rounded-md bg-emerald-950/30 text-emerald-400 border border-emerald-800/50 font-semibold flex items-center gap-1.5">
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
              <span>{{ t('inc_btn_ack_done') }} ({{ problem.acknowledged_by }})</span>
            </span>

            <button
              v-if="problem.auto_fix_meta?.can_run_manual && !problem.is_ignored"
              type="button"
              @click="$emit('run-auto-fix', problem)"
              class="px-3 py-1.5 rounded-md bg-cyan-950/60 hover:bg-cyan-900/70 text-cyan-300 border border-cyan-700/60 font-semibold transition cursor-pointer flex items-center gap-1.5"
              :title="problem.auto_fix_meta?.summary || 'Run Auto-Fix'"
            >
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>
              <span>{{ t('inc_btn_run_autofix') }}</span>
            </button>
          </template>

          <button
            v-if="problem.network_device_id"
            type="button"
            @click="$emit('open-workspace', { server_id: problem.server_id, problem })"
            class="px-3 py-1.5 rounded-md bg-noc-void hover:bg-noc-elevated text-noc-text border border-noc-border hover:border-cyan-500 font-semibold transition cursor-pointer flex items-center gap-1.5"
          >
            <svg class="w-3.5 h-3.5 text-noc-accent" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/></svg>
            <span>Device Details</span>
          </button>
          <button
            v-if="problem.probe_id"
            type="button"
            @click="$emit('open-workspace', { server_id: problem.server_id, problem })"
            class="px-3 py-1.5 rounded-md bg-noc-void hover:bg-noc-elevated text-noc-text border border-noc-border hover:border-cyan-500 font-semibold transition cursor-pointer flex items-center gap-1.5"
          >
            <svg class="w-3.5 h-3.5 text-noc-accent" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
            <span>Endpoint History</span>
          </button>
          <button
            v-if="problem.server_id"
            type="button"
            @click="$emit('open-workspace', { server_id: problem.server_id, problem, forceServer: true })"
            class="px-3 py-1.5 rounded-md bg-noc-void hover:bg-noc-elevated text-noc-text border border-noc-border hover:border-cyan-500 font-semibold transition cursor-pointer flex items-center gap-1.5"
            title="Open Host Workspace for this server"
          >
            <svg class="w-3.5 h-3.5 text-noc-accent" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect width="20" height="8" x="2" y="2" rx="2" ry="2"/><rect width="20" height="8" x="2" y="14" rx="2" ry="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/></svg>
            <span>{{ t('inc_btn_workspace') }}</span>
          </button>
        </div>

        <template v-if="canOperate">
          <button
            v-if="problem.is_ignored"
            type="button"
            @click="$emit('unignore', problem.id)"
            class="px-3 py-1.5 rounded-md bg-noc-void hover:bg-noc-elevated text-noc-text border border-noc-border font-semibold transition cursor-pointer"
          >{{ t('inc_btn_unignore') }}</button>
          <button
            v-else
            type="button"
            @click="$emit('open-ignore-modal', problem)"
            class="px-3 py-1.5 rounded-md bg-amber-950/40 hover:bg-amber-900/60 text-amber-300 border border-amber-700/60 font-semibold transition cursor-pointer"
          >{{ t('inc_btn_ignore') }}</button>
        </template>
      </div>
    </template>
  </div>
</template>

<script setup>
import { useI18n } from '../../i18n'
import { formatIncidentTime, formatIncidentDuration, formatIncidentMessage, formatIncidentTip, severityBadgeClass, autoFixBadgeClass } from '../../utils/formatters'

const { t, locale } = useI18n()

defineProps({
  problem: { type: Object, default: null },
  totalCount: { type: Number, default: 0 },
  canOperate: { type: Boolean, default: false },
})

defineEmits(['ack', 'unignore', 'open-ignore-modal', 'run-auto-fix', 'open-workspace', 'open-detail'])
</script>
