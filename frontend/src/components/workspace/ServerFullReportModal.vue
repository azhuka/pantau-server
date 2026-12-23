<template>
  <div v-if="isOpen" v-show="!isMinimized" class="fixed inset-0 z-[20000] bg-black/85 flex items-center justify-center p-4 select-none">
    <div class="noc-panel rounded-xl max-w-6xl w-full max-h-[90vh] flex flex-col shadow-lg border border-cyan-500/40">

      <!-- Header -->
      <div class="p-4 border-b border-gray-800 flex items-center justify-between gap-3 shrink-0 bg-noc-surface flex-wrap">
        <div class="flex items-center gap-2">
          <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
          </svg>
          <h2 class="text-xs font-bold text-cyan-300 uppercase tracking-wider">Server Report: {{ report?.host?.hostname || server?.hostname || 'Server' }}</h2>
        </div>

        <!-- 2 Separated Report Mode Buttons -->
        <div class="flex items-center gap-2 flex-wrap">
          <div class="inline-flex bg-noc-void border border-cyan-900/50 rounded p-0.5 text-[11px] gap-0.5">
            <button type="button" @click="reportMode = 'host'" class="px-2.5 py-1 rounded transition cursor-pointer" :class="reportMode === 'host' ? 'bg-cyan-900/80 text-cyan-200 font-bold' : 'text-gray-400 hover:text-white'">Host &amp; System Report</button>
            <button type="button" @click="reportMode = 'incidents'" class="px-2.5 py-1 rounded transition cursor-pointer" :class="reportMode === 'incidents' ? 'bg-amber-900/70 text-amber-200 font-bold' : 'text-gray-400 hover:text-white'">Incident History Report</button>
          </div>
          <div class="inline-flex bg-noc-void border border-cyan-900/50 rounded p-0.5 text-[11px]">
            <button v-for="r in ranges" :key="r.id" type="button" @click="selectedRange = r.id" class="px-2 py-0.5 rounded transition cursor-pointer" :class="selectedRange === r.id ? 'bg-cyan-950 text-cyan-300 font-bold' : 'text-gray-400 hover:text-white'">{{ r.label }}</button>
          </div>
          <button type="button" @click="minimize" class="p-1 text-gray-400 hover:text-cyan-300 rounded hover:bg-gray-800/70 transition cursor-pointer" title="Minimize" aria-label="Minimize">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="5" y1="12" x2="19" y2="12"/></svg>
          </button>
          <button type="button" @click="$emit('close')" class="p-1 text-gray-400 hover:text-white rounded hover:bg-gray-800/70 transition cursor-pointer" title="Close" aria-label="Close">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
      </div>

      <!-- Body -->
      <div class="p-4 overflow-y-auto space-y-4 text-xs flex-1">
        <div v-if="loading" class="py-10 text-center text-gray-400">Loading report...</div>
        <div v-else-if="errorMsg" class="py-10 text-center text-rose-400">{{ errorMsg }}</div>
        <template v-else-if="report && reportMode === 'host'">
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">CPU ({{ report.host.cpu_cores || '-' }} Cores)</div>
              <div class="text-sm font-black text-cyan-300 mt-0.5">{{ fmtPct(report.performance.cpu_avg) }} avg / {{ fmtPct(report.performance.cpu_max) }} max</div>
              <div class="text-[10px] text-gray-500 truncate">{{ report.host.cpu_model }}</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">RAM ({{ fmtBytes(report.host.ram_total_bytes) }})</div>
              <div class="text-sm font-black text-emerald-400 mt-0.5">{{ fmtPct(report.performance.ram_avg) }} avg / {{ fmtPct(report.performance.ram_max) }} max</div>
              <div class="text-[10px] text-gray-500">Load1 avg: {{ report.performance.load1_avg ?? '-' }}</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Services &amp; Ports</div>
              <div class="text-sm font-black text-cyan-300 mt-0.5">{{ report.services.length }} services · {{ report.listening_ports.length }} ports</div>
              <div class="text-[10px] text-gray-500">{{ report.accounts.length }} accounts · {{ report.cron?.jobs_count ?? 0 }} cron</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Firewall &amp; Updates</div>
              <div class="text-sm font-black text-gray-100 mt-0.5">{{ report.firewall?.backend || '-' }} ({{ report.firewall?.status }})</div>
              <div class="text-[10px] text-gray-500">{{ report.pending_packages.length }} updates · {{ report.fim?.paths?.length ?? 0 }} FIM paths</div>
            </div>
          </div>
          <ServerReportCoreSections :report="report" :fmt-bytes="fmtBytes" />
          <ServerReportSecuritySections :report="report" />
        </template>
        <ServerReportIncidentsSection v-else-if="report && reportMode === 'incidents'" :report="report" />
      </div>

      <!-- Footer -->
      <div class="p-4 border-t border-gray-800 flex flex-wrap items-center justify-between gap-2 shrink-0 bg-noc-surface">
        <div class="text-[10px] text-gray-500" v-if="report">
          <span v-if="reportMode === 'host'">Host Identity &amp; State · {{ report.services.length }} services, {{ report.listening_ports.length }} ports, {{ report.pending_packages.length }} updates</span>
          <span v-else>Incident History ({{ report.range }}) · {{ report.incidents.length }} incidents recorded</span>
          · Generated {{ parseUtcDate(report.generated_at).toLocaleString() }} by {{ report.generated_by }}
        </div>
        <div class="flex items-center gap-2 ml-auto">
          <button type="button" :disabled="!report" @click="handleExportCsv" class="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-200 text-xs font-bold transition cursor-pointer disabled:opacity-40">Export CSV</button>
          <button type="button" :disabled="!report" @click="handleSavePdf" class="px-3 py-1.5 rounded bg-emerald-900/70 border border-emerald-500/50 hover:bg-emerald-800 text-emerald-200 text-xs font-bold transition cursor-pointer disabled:opacity-40">Save PDF</button>
          <button type="button" @click="$emit('close')" class="px-4 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white text-xs font-bold transition cursor-pointer">Close</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { parseUtcDate } from '../../utils/formatters'
import { ref, watch } from 'vue'
import { apiFetch } from '../../utils/api'
import { useModalEsc } from '../../utils/useModalEsc'
import { useModalMinimize } from '../../utils/useModalMinimize'
import { exportServerHostReportCsv, printServerHostReportHtml, exportServerIncidentsReportCsv, printServerIncidentsReportHtml } from '../../utils/exportReports'
import ServerReportCoreSections from './ServerReportCoreSections.vue'
import ServerReportSecuritySections from './ServerReportSecuritySections.vue'
import ServerReportIncidentsSection from './ServerReportIncidentsSection.vue'

const props = defineProps({ isOpen: { type: Boolean, default: false }, serverId: { type: [Number, String], default: null }, server: { type: Object, default: null } })
const emit = defineEmits(['close'])

const reportMode = ref('host')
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

const handleExportCsv = () => (reportMode.value === 'incidents' ? exportServerIncidentsReportCsv(report.value) : exportServerHostReportCsv(report.value))
const handleSavePdf = () => (reportMode.value === 'incidents' ? printServerIncidentsReportHtml(report.value) : printServerHostReportHtml(report.value))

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
const { isMinimized, minimize } = useModalMinimize({
  id: 'server-report',
  isOpen: () => props.isOpen,
  title: () => `Server Report: ${report.value?.host?.hostname || props.server?.hostname || 'Server'}`,
  subtitle: () => (reportMode.value === 'incidents' ? 'Incident History Report' : 'Host & System Report'),
  onClose: () => emit('close'),
})
useModalEsc(() => props.isOpen && !isMinimized.value, () => emit('close'))
</script>
