<template>
  <div v-if="isOpen" class="fixed inset-0 z-[20000] bg-black/85 backdrop-blur-sm flex items-center justify-center p-4 font-mono select-none">
    <div class="hud-tactical-card rounded-xl max-w-6xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-cyan-500/40">
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>

      <!-- Header -->
      <div class="p-4 border-b border-gray-800 flex items-center justify-between gap-3 shrink-0 bg-[#070c18] flex-wrap">
        <div class="flex items-center gap-2">
          <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
          </svg>
          <h2 class="text-xs font-bold text-cyan-300 uppercase tracking-wider">Server Report — {{ report?.host?.hostname || server?.hostname || 'Server' }}</h2>
        </div>
        <div class="flex items-center gap-2">
          <div class="inline-flex bg-[#050811] border border-cyan-900/50 rounded p-0.5 text-[11px]">
            <button v-for="r in ranges" :key="r.id" type="button" @click="selectedRange = r.id" class="px-2 py-0.5 rounded transition cursor-pointer" :class="selectedRange === r.id ? 'bg-cyan-950 text-cyan-300 font-bold' : 'text-gray-400 hover:text-white'">{{ r.label }}</button>
          </div>
          <button type="button" @click="$emit('close')" class="p-1 text-gray-400 hover:text-white rounded hover:bg-gray-800/70 transition cursor-pointer" title="Close">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
      </div>

      <!-- Body -->
      <div class="p-4 overflow-y-auto space-y-4 text-xs flex-1">
        <div v-if="loading" class="py-10 text-center text-gray-400">Compiling server report...</div>
        <div v-else-if="errorMsg" class="py-10 text-center text-rose-400">{{ errorMsg }}</div>
        <template v-else-if="report">
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <div class="bg-[#050811] border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">CPU ({{ report.host.cpu_cores || '-' }} Cores)</div>
              <div class="text-sm font-black text-cyan-300 mt-0.5">{{ fmtPct(report.performance.cpu_avg) }} avg / {{ fmtPct(report.performance.cpu_max) }} max</div>
              <div class="text-[10px] text-gray-500 truncate">{{ report.host.cpu_model }}</div>
            </div>
            <div class="bg-[#050811] border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">RAM ({{ fmtBytes(report.host.ram_total_bytes) }})</div>
              <div class="text-sm font-black text-emerald-400 mt-0.5">{{ fmtPct(report.performance.ram_avg) }} avg / {{ fmtPct(report.performance.ram_max) }} max</div>
              <div class="text-[10px] text-gray-500">Load1 avg: {{ report.performance.load1_avg ?? '-' }}</div>
            </div>
            <div class="bg-[#050811] border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Incidents &amp; MTTR</div>
              <div class="text-sm font-black text-amber-300 mt-0.5">{{ report.incident_summary.total_incidents }} ({{ report.incident_summary.active_incidents }} active)</div>
              <div class="text-[10px] text-gray-500">MTTR: {{ report.incident_summary.mttr_minutes != null ? `${report.incident_summary.mttr_minutes} min` : '-' }}</div>
            </div>
            <div class="bg-[#050811] border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Firewall &amp; Updates</div>
              <div class="text-sm font-black text-gray-100 mt-0.5">{{ report.firewall?.backend || '-' }} ({{ report.firewall?.status }})</div>
              <div class="text-[10px] text-gray-500">{{ report.pending_packages.length }} updates · {{ report.listening_ports.length }} ports</div>
            </div>
          </div>

          <!-- Storage & Network -->
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div class="bg-[#050811] border border-gray-800 rounded-lg overflow-hidden">
              <div class="px-3 py-1.5 bg-[#080d1a] border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase">Storage Partitions ({{ report.storage.length }})</div>
              <table class="w-full text-left text-[11px]">
                <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('ws_col_mount') || 'Mount' }}</th><th class="py-1.5 px-3 text-right">{{ t('ws_col_used') || 'Used' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_util_pct') || 'Util (%)' }}</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="(d, idx) in report.storage" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ d.mount }}</td><td class="py-1.5 px-3 text-right text-gray-400">{{ fmtBytes(d.used_bytes) }} / {{ fmtBytes(d.total_bytes) }}</td><td class="py-1.5 px-3 text-right text-cyan-300 font-bold">{{ d.used_pct }}%</td></tr>
                </tbody>
              </table>
            </div>
            <div class="bg-[#050811] border border-gray-800 rounded-lg overflow-hidden">
              <div class="px-3 py-1.5 bg-[#080d1a] border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase">Network Interfaces ({{ report.network.length }})</div>
              <table class="w-full text-left text-[11px]">
                <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_iface') || 'Interface' }}</th><th class="py-1.5 px-3">{{ t('col_status') || 'Status' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_rate') || 'RX / TX' }}</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="(n, idx) in report.network" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ n.iface }}</td><td class="py-1.5 px-3"><span :class="n.is_up ? 'text-emerald-400' : 'text-rose-400'">{{ n.is_up ? 'UP' : 'DOWN' }}</span></td><td class="py-1.5 px-3 text-right text-gray-300">{{ Math.round(n.rx_rate) }} / {{ Math.round(n.tx_rate) }} B/s</td></tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Services & Listening Ports -->
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div class="bg-[#050811] border border-gray-800 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
              <div class="px-3 py-1.5 bg-[#080d1a] border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Monitored Services ({{ report.services.length }})</div>
              <table class="w-full text-left text-[11px]">
                <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_service') || 'Service' }}</th><th class="py-1.5 px-3">{{ t('col_status') || 'Status' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_uptime') || 'Uptime' }}</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="(s, idx) in report.services" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ s.service_name }}</td><td class="py-1.5 px-3"><span :class="s.status === 'UP' ? 'text-emerald-400' : 'text-rose-400'">{{ s.status }}</span></td><td class="py-1.5 px-3 text-right text-gray-300">{{ s.uptime_pct != null ? `${s.uptime_pct}%` : '-' }}</td></tr>
                </tbody>
              </table>
            </div>
            <div class="bg-[#050811] border border-gray-800 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
              <div class="px-3 py-1.5 bg-[#080d1a] border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Listening Ports ({{ report.listening_ports.length }})</div>
              <table class="w-full text-left text-[11px]">
                <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_port') || 'Port' }}</th><th class="py-1.5 px-3">{{ t('col_scope') || 'Scope' }}</th><th class="py-1.5 px-3">{{ t('col_process') || 'Process' }}</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="(pt, idx) in report.listening_ports" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ pt.proto }} :{{ pt.port }}</td><td class="py-1.5 px-3 text-cyan-300">{{ pt.scope }}</td><td class="py-1.5 px-3 text-gray-300">{{ pt.process }}</td></tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Accounts, Packages, FIM, Incidents Summary -->
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div class="bg-[#050811] border border-gray-800 rounded-lg overflow-hidden max-h-52 overflow-y-auto">
              <div class="px-3 py-1.5 bg-[#080d1a] border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Accounts ({{ report.accounts.length }}) &amp; Pending Packages ({{ report.pending_packages.length }})</div>
              <table class="w-full text-left text-[11px]">
                <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_user') || 'User' }}</th><th class="py-1.5 px-3">{{ t('col_role') || 'Privilege' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_sessions') || 'Sessions' }}</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="(a, idx) in report.accounts" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ a.user }}</td><td class="py-1.5 px-3 text-amber-300">{{ a.is_sudo ? 'SUDO' : 'USER' }}</td><td class="py-1.5 px-3 text-right text-gray-300">{{ a.active_sessions }}</td></tr>
                </tbody>
              </table>
            </div>
            <div class="bg-[#050811] border border-gray-800 rounded-lg overflow-hidden max-h-52 overflow-y-auto">
              <div class="px-3 py-1.5 bg-[#080d1a] border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Recent Incidents ({{ report.incidents.length }}) &amp; FIM ({{ report.fim.paths.length }} paths)</div>
              <table class="w-full text-left text-[11px]">
                <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_status') || 'Status' }}</th><th class="py-1.5 px-3">{{ t('col_severity') || 'Sev' }}</th><th class="py-1.5 px-3">{{ t('col_description') || 'Description' }}</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="i in report.incidents.slice(0, 30)" :key="i.id"><td class="py-1.5 px-3" :class="i.status === 'CLOSED' ? 'text-emerald-400' : 'text-rose-400'">{{ i.status }}</td><td class="py-1.5 px-3 text-gray-300">{{ i.severity }}</td><td class="py-1.5 px-3 text-gray-300 truncate max-w-[240px]">{{ i.message }}</td></tr>
                </tbody>
              </table>
            </div>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div class="p-4 border-t border-gray-800 flex flex-wrap items-center justify-between gap-2 shrink-0 bg-[#070c18]">
        <div class="text-[10px] text-gray-500" v-if="report">Generated {{ new Date(report.generated_at).toLocaleString() }} by {{ report.generated_by }} · Export includes all {{ report.listening_ports.length }} ports, {{ report.pending_packages.length }} updates, {{ report.fim.paths.length }} FIM paths &amp; {{ report.incidents.length }} incidents.</div>
        <div class="flex items-center gap-2 ml-auto">
          <button type="button" :disabled="!report" @click="exportServerFullReportCsv(report)" class="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-200 text-xs font-bold transition cursor-pointer disabled:opacity-40">Export CSV</button>
          <button type="button" :disabled="!report" @click="printServerFullReportHtml(report)" class="px-3 py-1.5 rounded bg-emerald-900/70 border border-emerald-500/50 hover:bg-emerald-800 text-emerald-200 text-xs font-bold transition cursor-pointer disabled:opacity-40">Save PDF</button>
          <button type="button" @click="$emit('close')" class="px-4 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white text-xs font-bold transition cursor-pointer">Close</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useI18n } from '../../i18n'
import { apiFetch } from '../../utils/api'
import { useModalEsc } from '../../utils/useModalEsc'
import { exportServerFullReportCsv, printServerFullReportHtml } from '../../utils/exportReports'

const { t } = useI18n()
const props = defineProps({ isOpen: { type: Boolean, default: false }, serverId: { type: [Number, String], default: null }, server: { type: Object, default: null } })
const emit = defineEmits(['close'])

const ranges = [{ id: 'today', label: 'Today' }, { id: '24h', label: '24h' }, { id: '7d', label: '7d' }, { id: '30d', label: '30d' }, { id: '90d', label: '90d' }]
const selectedRange = ref('30d')
const loading = ref(false)
const errorMsg = ref('')
const report = ref(null)

const fmtPct = (v) => (v == null ? '-' : `${Number(v).toFixed(1)}%`)
const fmtBytes = (b) => {
  const n = Number(b || 0)
  return n >= 1024 ** 3 ? `${(n / 1024 ** 3).toFixed(1)} GB` : `${(n / 1024 ** 2).toFixed(1)} MB`
}

async function fetchReport() {
  if (!props.isOpen || !props.serverId) return
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await apiFetch(`/api/reports/server/${props.serverId}?range=${selectedRange.value}`)
    const ct = res.headers.get('content-type') || ''
    if (!ct.includes('application/json')) throw new Error(`Server returned HTTP ${res.status}`)
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Failed to generate server report')
    report.value = data
  } catch (err) {
    errorMsg.value = err.message || 'Failed to load server report'
  } finally {
    loading.value = false
  }
}

watch([() => props.isOpen, selectedRange, () => props.serverId], ([open]) => { if (open) fetchReport() })
useModalEsc(() => props.isOpen, () => emit('close'))
</script>
