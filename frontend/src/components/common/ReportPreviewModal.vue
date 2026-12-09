<template>
  <div v-if="isOpen" class="fixed inset-0 z-[20000] bg-black/85 flex items-center justify-center p-4 select-none">
    <div class="noc-panel rounded-xl max-w-5xl w-full max-h-[90vh] flex flex-col shadow-lg border border-cyan-500/40">

      <!-- Header -->
      <div class="p-4 border-b border-gray-800 flex items-center justify-between gap-3 shrink-0 bg-noc-surface flex-wrap">
        <div class="flex items-center gap-2">
          <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
            <line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
          </svg>
          <h2 class="text-xs font-bold text-cyan-300 uppercase tracking-wider">
            {{ scope === 'endpoints' ? 'Endpoint SLA & Availability Report' : 'Server SLA & Health Report' }}
          </h2>
        </div>

        <div class="flex items-center gap-2">
          <div class="inline-flex bg-noc-void border border-cyan-900/50 rounded p-0.5 text-[11px]">
            <button
              v-for="r in ranges"
              :key="r.id"
              type="button"
              @click="selectedRange = r.id"
              class="px-2 py-0.5 rounded transition cursor-pointer"
              :class="selectedRange === r.id ? 'bg-cyan-950 text-cyan-300 font-bold' : 'text-gray-400 hover:text-white'"
            >
              {{ r.label }}
            </button>
          </div>
          <button type="button" @click="$emit('close')" class="p-1 text-gray-400 hover:text-white rounded hover:bg-gray-800/70 transition cursor-pointer" title="Close" aria-label="Close">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
      </div>

      <!-- Body -->
      <div class="p-4 overflow-y-auto space-y-4 text-xs flex-1">
        <div v-if="loading" class="py-10 text-center text-gray-400">Generating report...</div>
        <div v-else-if="errorMsg" class="py-10 text-center text-rose-400">{{ errorMsg }}</div>
        <template v-else-if="report">
          <!-- Server KPI Strip -->
          <div v-if="scope === 'servers'" class="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Servers Online</div>
              <div class="text-base font-black text-emerald-400 mt-0.5">{{ report.summary.availability_pct }}%</div>
              <div class="text-[10px] text-gray-500">{{ report.summary.online_assets }} / {{ report.summary.total_assets }} online</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Total Incidents</div>
              <div class="text-base font-black text-gray-100 mt-0.5">{{ report.summary.total_incidents }}</div>
              <div class="text-[10px] text-amber-400">{{ report.summary.active_incidents }} active</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Resolved</div>
              <div class="text-base font-black text-cyan-300 mt-0.5">{{ report.summary.resolved_incidents }}</div>
              <div class="text-[10px] text-gray-500">in {{ selectedRange }}</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">MTTR</div>
              <div class="text-base font-black text-purple-300 mt-0.5">{{ report.summary.mttr_minutes != null ? `${report.summary.mttr_minutes}m` : '-' }}</div>
              <div class="text-[10px] text-gray-500">mean recovery</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Severe Alerts</div>
              <div class="text-base font-black text-rose-400 mt-0.5">{{ (report.summary.severity?.danger || 0) + (report.summary.severity?.critical || 0) }}</div>
              <div class="text-[10px] text-gray-500">D:{{ report.summary.severity?.danger || 0 }} · C:{{ report.summary.severity?.critical || 0 }}</div>
            </div>
          </div>

          <!-- Endpoint KPI Strip -->
          <div v-else class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Endpoint Availability</div>
              <div class="text-base font-black text-emerald-400 mt-0.5">{{ epSummary.availPct }}%</div>
              <div class="text-[10px] text-gray-500">{{ epSummary.up }} / {{ epSummary.total }} UP</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Total Endpoints</div>
              <div class="text-base font-black text-gray-100 mt-0.5">{{ epSummary.total }}</div>
              <div class="text-[10px] text-gray-500">active probes</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Down / Alerts</div>
              <div class="text-base font-black" :class="epSummary.down > 0 ? 'text-rose-400' : 'text-emerald-400'">{{ epSummary.down }}</div>
              <div class="text-[10px] text-gray-500">unreachable targets</div>
            </div>
            <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Avg Latency</div>
              <div class="text-base font-black text-cyan-300 mt-0.5">{{ epSummary.avgLat != null ? `${epSummary.avgLat} ms` : '-' }}</div>
              <div class="text-[10px] text-gray-500">across active probes</div>
            </div>
          </div>

          <!-- Servers Table -->
          <div v-if="scope === 'servers'" class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden">
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse text-[11px]">
                <thead>
                  <tr class="bg-noc-surface border-b border-gray-800 text-[10px] text-gray-400 font-bold">
                    <th class="py-2 px-3">{{ t('col_server') || 'Server' }}</th>
                    <th class="py-2 px-3">{{ t('col_group') || 'Group' }}</th>
                    <th class="py-2 px-3">{{ t('col_status') || 'Status' }}</th>
                    <th class="py-2 px-3 text-right">{{ t('col_cpu_avg_max') || 'CPU Avg / Max' }}</th>
                    <th class="py-2 px-3 text-right">{{ t('col_ram_avg_max') || 'RAM Avg / Max' }}</th>
                    <th class="py-2 px-3 text-right">{{ t('col_disk_max') || 'Disk Max' }}</th>
                    <th class="py-2 px-3 text-right">{{ t('col_incidents') || 'Incidents' }}</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-800/60">
                  <tr v-for="a in report.assets" :key="a.id" class="hover:bg-gray-800/30">
                    <td class="py-2 px-3"><div class="font-bold text-gray-200">{{ a.hostname }}</div><div class="text-[10px] text-gray-500">{{ a.ip_address }} · {{ a.os_label }}</div></td>
                    <td class="py-2 px-3 text-gray-300">{{ a.group_name }}</td>
                    <td class="py-2 px-3"><span class="px-1.5 py-0.5 rounded text-[10px] font-bold" :class="a.is_online ? 'bg-emerald-950 text-emerald-300 border border-emerald-800' : 'bg-rose-950 text-rose-300 border border-rose-800'">{{ a.is_online ? 'ONLINE' : 'OFFLINE' }}</span></td>
                    <td class="py-2 px-3 text-right text-gray-300">{{ fmtPct(a.cpu_avg) }} / {{ fmtPct(a.cpu_max) }}</td>
                    <td class="py-2 px-3 text-right text-gray-300">{{ fmtPct(a.ram_avg) }} / {{ fmtPct(a.ram_max) }}</td>
                    <td class="py-2 px-3 text-right text-gray-300">{{ fmtPct(a.disk_pct) }}</td>
                    <td class="py-2 px-3 text-right text-gray-300">{{ a.incidents_total }} ({{ a.incidents_active }} active)</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Endpoints Table -->
          <div v-else class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden">
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse text-[11px]">
                <thead>
                  <tr class="bg-noc-surface border-b border-gray-800 text-[10px] text-gray-400 font-bold">
                    <th class="py-2 px-3">{{ t('col_endpoint') || 'Endpoint' }}</th>
                    <th class="py-2 px-3">{{ t('col_type') || 'Type' }}</th>
                    <th class="py-2 px-3">{{ t('col_target') || 'Target' }}</th>
                    <th class="py-2 px-3">{{ t('col_status') || 'Status' }}</th>
                    <th class="py-2 px-3 text-right">{{ t('col_latency') || 'Latency' }}</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-800/60">
                  <tr v-for="ep in report.endpoints" :key="ep.id" class="hover:bg-gray-800/30">
                    <td class="py-2 px-3 font-bold text-gray-200">{{ ep.name }}</td>
                    <td class="py-2 px-3 text-cyan-300">{{ ep.type }}</td>
                    <td class="py-2 px-3 text-gray-300">{{ ep.target }}</td>
                    <td class="py-2 px-3"><span class="px-1.5 py-0.5 rounded text-[10px] font-bold" :class="ep.status === 'UP' ? 'bg-emerald-950 text-emerald-300 border border-emerald-800' : 'bg-rose-950 text-rose-300 border border-rose-800'">{{ ep.status }}</span></td>
                    <td class="py-2 px-3 text-right text-gray-300">{{ ep.latency_ms != null ? `${ep.latency_ms} ms` : '-' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div class="p-4 border-t border-gray-800 flex flex-wrap items-center justify-between gap-2 shrink-0 bg-noc-surface">
        <div class="text-[10px] text-gray-500" v-if="report">Generated {{ parseUtcDate(report.generated_at).toLocaleString() }} by {{ report.generated_by }}</div>
        <div class="flex items-center gap-2 ml-auto">
          <button type="button" :disabled="!report" @click="downloadCsv" :title="report ? 'Export CSV' : 'Report not loaded yet'" class="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-200 text-xs font-bold transition cursor-pointer">Export CSV</button>
          <button type="button" :disabled="!report" @click="printSlaReportHtml(report, scope)" :title="report ? 'Open SLA Report (PDF)' : 'Report not loaded yet'" class="px-3 py-1.5 rounded bg-emerald-900/70 border border-emerald-500/50 hover:bg-emerald-800 text-emerald-200 text-xs font-bold transition cursor-pointer">SLA Report (PDF)</button>
          <button type="button" @click="$emit('close')" class="px-4 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white text-xs font-bold transition cursor-pointer">Close</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { parseUtcDate } from '../../utils/formatters'
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../i18n'
import { apiFetch } from '../../utils/api'
import { useModalEsc } from '../../utils/useModalEsc'
import { exportCsv, printSlaReportHtml } from '../../utils/exportReports'

const { t } = useI18n()
const props = defineProps({
  isOpen: { type: Boolean, default: false },
  scope: { type: String, default: 'servers' },
  serverId: { type: [Number, String], default: null },
  groupName: { type: String, default: '' },
})
const emit = defineEmits(['close'])

const ranges = [{ id: 'today', label: 'Today' }, { id: '24h', label: '24h' }, { id: '7d', label: '7d' }, { id: '30d', label: '30d' }, { id: '90d', label: '90d' }]
const selectedRange = ref('30d')
const loading = ref(false)
const errorMsg = ref('')
const report = ref(null)
const fmtPct = (v) => (v == null ? '-' : `${Number(v).toFixed(1)}%`)

const epSummary = computed(() => {
  const eps = report.value?.endpoints || []
  const up = eps.filter((e) => e.status === 'UP').length
  const lats = eps.map((e) => e.latency_ms).filter((v) => v != null)
  const avgLat = lats.length ? (lats.reduce((a, b) => a + b, 0) / lats.length).toFixed(1) : null
  return { total: eps.length, up, down: eps.length - up, availPct: eps.length ? ((up / eps.length) * 100).toFixed(1) : '100.0', avgLat }
})

async function fetchReport() {
  if (!props.isOpen) return
  loading.value = true
  errorMsg.value = ''
  try {
    const params = new URLSearchParams({ range: selectedRange.value })
    if (props.serverId) params.set('server_id', String(props.serverId))
    if (props.groupName) params.set('group_name', props.groupName)
    const res = await apiFetch(`/api/reports/sla?${params.toString()}`)
    const ct = res.headers.get('content-type') || ''
    if (!ct.includes('application/json')) throw new Error(`Server returned HTTP ${res.status} (non-JSON response)`)
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Failed to generate report')
    report.value = data
  } catch (err) {
    errorMsg.value = err.message || 'Failed to load report'
  } finally {
    loading.value = false
  }
}

watch([() => props.isOpen, selectedRange, () => props.serverId, () => props.groupName], ([open]) => { if (open) fetchReport() })

function downloadCsv() {
  if (!report.value) return
  const day = new Date().toISOString().slice(0, 10)
  if (props.scope === 'endpoints') {
    const headers = ['Endpoint', 'Type', 'Target', 'Status', 'Latency (ms)']
    const rows = (report.value.endpoints || []).map((e) => [e.name, e.type, e.target, e.status, e.latency_ms ?? ''])
    exportCsv(`pantau-endpoint-sla-${selectedRange.value}-${day}.csv`, headers, rows)
    return
  }
  const headers = ['Hostname', 'IP Address', 'Group', 'OS', 'Agent Version', 'Status', 'CPU Avg (%)', 'CPU Max (%)', 'RAM Avg (%)', 'RAM Max (%)', 'Disk Max (%)', 'Total Incidents', 'Active Incidents']
  const rows = (report.value.assets || []).map((a) => [a.hostname, a.ip_address, a.group_name, a.os_label, a.agent_version, a.is_online ? 'ONLINE' : 'OFFLINE', a.cpu_avg ?? '', a.cpu_max ?? '', a.ram_avg ?? '', a.ram_max ?? '', a.disk_pct ?? '', a.incidents_total, a.incidents_active])
  exportCsv(`pantau-server-sla-${selectedRange.value}-${day}.csv`, headers, rows)
}

useModalEsc(() => props.isOpen, () => emit('close'))
</script>
