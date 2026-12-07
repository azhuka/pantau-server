<template>
  <div class="space-y-3">
    <!-- Listening Ports & Firewall -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Listening Ports ({{ report.listening_ports.length }})</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_port') || 'Port' }}</th><th class="py-1.5 px-3">{{ t('col_scope') || 'Scope' }}</th><th class="py-1.5 px-3">{{ t('col_process') || 'Process' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_pid') || 'PID' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(pt, idx) in report.listening_ports" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ pt.proto }} {{ pt.ip }}:{{ pt.port }}</td><td class="py-1.5 px-3 text-cyan-300">{{ pt.scope }}</td><td class="py-1.5 px-3 text-gray-300">{{ pt.process }}</td><td class="py-1.5 px-3 text-right text-gray-400">{{ pt.pid ?? '-' }}</td></tr>
          </tbody>
        </table>
      </div>
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Firewall: {{ report.firewall?.backend || '-' }} ({{ report.firewall?.status }}) · {{ report.firewall?.rules_count ?? 0 }} Rules</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_rule') || 'Rule / Blocked IP' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(ip, idx) in (report.firewall?.blocked_ips || [])" :key="'blk-' + idx"><td class="py-1.5 px-3 text-rose-400 font-bold">BLOCKED: {{ ip }}</td></tr>
            <tr v-for="(rl, idx) in (report.firewall?.rules || [])" :key="'rl-' + idx"><td class="py-1.5 px-3 text-gray-300 font-mono text-[10px]">{{ typeof rl === 'string' ? rl : JSON.stringify(rl) }}</td></tr>
            <tr v-if="!(report.firewall?.rules || []).length && !(report.firewall?.blocked_ips || []).length"><td class="py-2 px-3 text-gray-500">No firewall rules reported.</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Accounts & Pending Packages -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-52 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">User Accounts ({{ report.accounts.length }})</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_user') || 'User' }}</th><th class="py-1.5 px-3">{{ t('col_role') || 'Privilege' }}</th><th class="py-1.5 px-3">{{ t('col_shell') || 'Shell' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_sessions') || 'Sessions' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(a, idx) in report.accounts" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ a.user }}</td><td class="py-1.5 px-3 text-amber-300">{{ a.is_sudo ? 'SUDO' : 'USER' }}{{ a.is_locked ? ' (LOCKED)' : '' }}</td><td class="py-1.5 px-3 text-gray-400 truncate max-w-[120px]">{{ a.shell }}</td><td class="py-1.5 px-3 text-right text-gray-300">{{ a.active_sessions }}</td></tr>
          </tbody>
        </table>
      </div>
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-52 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Pending OS Package Upgrades ({{ report.pending_packages.length }})</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_package') || 'Package' }}</th><th class="py-1.5 px-3">{{ t('col_version') || 'Target Version' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(pk, idx) in report.pending_packages" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ pk.name }}</td><td class="py-1.5 px-3 text-amber-300">{{ pk.version }}</td></tr>
            <tr v-if="!report.pending_packages.length"><td colspan="2" class="py-2 px-3 text-emerald-400">System packages up to date.</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- SSL Certificates & Cron / Timers -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-52 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">SSL Certificates ({{ (report.ssl_certs || []).length }})</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_domain') || 'Domains' }}</th><th class="py-1.5 px-3">{{ t('col_status') || 'Status' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_days') || 'Days Left' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(c, idx) in (report.ssl_certs || [])" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold truncate max-w-[200px]" :title="c.path">{{ c.domains }}</td><td class="py-1.5 px-3" :class="c.status === 'VALID' ? 'text-emerald-400' : 'text-rose-400'">{{ c.status }}</td><td class="py-1.5 px-3 text-right text-gray-300">{{ c.days_left ?? '-' }}</td></tr>
            <tr v-if="!(report.ssl_certs || []).length"><td colspan="3" class="py-2 px-3 text-gray-500">No SSL certificates discovered.</td></tr>
          </tbody>
        </table>
      </div>
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-52 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Cron Jobs ({{ report.cron?.jobs_count ?? 0 }}) &amp; Timers ({{ report.cron?.timers_count ?? 0 }})</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_schedule') || 'Schedule / Timer' }}</th><th class="py-1.5 px-3">{{ t('col_user') || 'User' }}</th><th class="py-1.5 px-3">{{ t('col_command') || 'Command / Unit' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(cj, idx) in (report.cron?.jobs || [])" :key="'cj-' + idx"><td class="py-1.5 px-3 text-cyan-300 whitespace-nowrap">{{ cj.schedule }}</td><td class="py-1.5 px-3 text-gray-400">{{ cj.user }}</td><td class="py-1.5 px-3 text-gray-300 truncate max-w-[180px]" :title="cj.command">{{ cj.command }}</td></tr>
            <tr v-for="(tm, idx) in (report.cron?.timers || [])" :key="'tm-' + idx"><td class="py-1.5 px-3 text-emerald-400 whitespace-nowrap">{{ tm.timer }}</td><td class="py-1.5 px-3 text-gray-400">systemd</td><td class="py-1.5 px-3 text-gray-300 truncate max-w-[180px]">{{ tm.activates }}</td></tr>
            <tr v-if="!(report.cron?.jobs || []).length && !(report.cron?.timers || []).length"><td colspan="3" class="py-2 px-3 text-gray-500">No cron jobs or timers.</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- FIM Paths & Events -->
    <div v-if="(report.fim?.paths || []).length || (report.fim?.events || []).length" class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-52 overflow-y-auto">
      <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">File Integrity Monitoring ({{ (report.fim?.paths || []).length }} Paths · {{ (report.fim?.events || []).length }} Events)</div>
      <table class="w-full text-left text-[11px]">
        <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_path') || 'Path' }}</th><th class="py-1.5 px-3">{{ t('col_status') || 'Status' }}</th><th class="py-1.5 px-3">{{ t('col_hash') || 'SHA-256' }}</th></tr></thead>
        <tbody class="divide-y divide-gray-800/50">
          <tr v-for="(fp, idx) in (report.fim?.paths || [])" :key="'fp-' + idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ fp.path }}</td><td class="py-1.5 px-3" :class="fp.status === 'ok' ? 'text-emerald-400' : 'text-rose-400'">{{ fp.status.toUpperCase() }}</td><td class="py-1.5 px-3 text-gray-400">{{ fp.sha256 }}</td></tr>
        </tbody>
      </table>
    </div>

    <!-- Action History -->
    <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
      <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Action History ({{ (report.action_history || []).length }})</div>
      <table class="w-full text-left text-[11px]">
        <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('dash_col_time') || 'Time' }}</th><th class="py-1.5 px-3">{{ t('audit_col_operator') || 'Operator' }}</th><th class="py-1.5 px-3">{{ t('ws_col_action') || 'Action' }}</th><th class="py-1.5 px-3">{{ t('audit_col_target') || 'Target' }}</th><th class="py-1.5 px-3">{{ t('col_status') || 'Status' }}</th></tr></thead>
        <tbody class="divide-y divide-gray-800/50">
          <tr v-for="act in (report.action_history || [])" :key="act.id"><td class="py-1.5 px-3 text-gray-400 whitespace-nowrap">{{ act.time ? parseUtcDate(act.time).toLocaleString() : '-' }}</td><td class="py-1.5 px-3 text-gray-200 font-bold">{{ act.user || 'System' }}</td><td class="py-1.5 px-3 text-cyan-300">{{ act.action_label || act.action }}</td><td class="py-1.5 px-3 text-gray-300 truncate max-w-[180px]">{{ act.target || '-' }}</td><td class="py-1.5 px-3 text-gray-300">{{ (act.status || 'INFO').toUpperCase() }}</td></tr>
          <tr v-if="!(report.action_history || []).length"><td colspan="5" class="py-2 px-3 text-gray-500">No operator actions recorded.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { parseUtcDate } from '../../utils/formatters'
import { useI18n } from '../../i18n'
const { t } = useI18n()
defineProps({ report: { type: Object, required: true } })
</script>
