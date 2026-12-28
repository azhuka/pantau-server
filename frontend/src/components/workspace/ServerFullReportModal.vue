<template>
  <NocModal
    :open="isOpen"
    :title="`Server Report: ${report?.host?.hostname || server?.hostname || 'Server'}`"
    size="2xl"
    z-index-class="z-[20000]"
    minimizable
    :minimized="isMinimized"
    @minimize="minimize"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
      </svg>
    </template>

    <template #header-extra>
      <div class="inline-flex bg-noc-void border border-noc-border rounded p-0.5 text-[11px] gap-0.5">
        <button type="button" @click="reportMode = 'host'" class="px-2.5 py-1 rounded transition cursor-pointer" :class="reportMode === 'host' ? 'bg-noc-accent/20 text-noc-accent font-bold' : 'text-noc-muted hover:text-noc-text'">Host &amp; System Report</button>
        <button type="button" @click="reportMode = 'incidents'" class="px-2.5 py-1 rounded transition cursor-pointer" :class="reportMode === 'incidents' ? 'bg-[var(--status-warn-bg)] text-[var(--status-warn-text)] font-bold' : 'text-noc-muted hover:text-noc-text'">Incident History Report</button>
      </div>
      <div class="inline-flex bg-noc-void border border-noc-border rounded p-0.5 text-[11px]">
        <button v-for="r in ranges" :key="r.id" type="button" @click="selectedRange = r.id" class="px-2 py-0.5 rounded transition cursor-pointer" :class="selectedRange === r.id ? 'bg-noc-accent/20 text-noc-accent font-bold' : 'text-noc-muted hover:text-noc-text'">{{ r.label }}</button>
      </div>
    </template>

    <div class="space-y-4 text-xs">
      <div v-if="loading" class="py-10 text-center text-noc-muted">Loading report...</div>
      <div v-else-if="errorMsg" class="py-10 text-center text-[var(--status-danger-text)]">{{ errorMsg }}</div>
      <template v-else-if="report && reportMode === 'host'">
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <div class="bg-noc-void border border-noc-border rounded-lg p-2.5">
            <div class="text-[10px] text-noc-muted uppercase font-bold">CPU ({{ report.host.cpu_cores || '-' }} Cores)</div>
            <div class="text-sm font-black text-noc-accent mt-0.5">{{ fmtPct(report.performance.cpu_avg) }} avg / {{ fmtPct(report.performance.cpu_max) }} max</div>
            <div class="text-[10px] text-noc-muted truncate">{{ report.host.cpu_model }}</div>
          </div>
          <div class="bg-noc-void border border-noc-border rounded-lg p-2.5">
            <div class="text-[10px] text-noc-muted uppercase font-bold">RAM ({{ fmtBytes(report.host.ram_total_bytes) }})</div>
            <div class="text-sm font-black text-[var(--status-ok-text)] mt-0.5">{{ fmtPct(report.performance.ram_avg) }} avg / {{ fmtPct(report.performance.ram_max) }} max</div>
            <div class="text-[10px] text-noc-muted">Load1 avg: {{ report.performance.load1_avg ?? '-' }}</div>
          </div>
          <div class="bg-noc-void border border-noc-border rounded-lg p-2.5">
            <div class="text-[10px] text-noc-muted uppercase font-bold">Services &amp; Ports</div>
            <div class="text-sm font-black text-noc-accent mt-0.5">{{ report.services.length }} services · {{ report.listening_ports.length }} ports</div>
            <div class="text-[10px] text-noc-muted">{{ report.accounts.length }} accounts · {{ report.cron?.jobs_count ?? 0 }} cron</div>
          </div>
          <div class="bg-noc-void border border-noc-border rounded-lg p-2.5">
            <div class="text-[10px] text-noc-muted uppercase font-bold">Firewall &amp; Updates</div>
            <div class="text-sm font-black text-noc-text mt-0.5">{{ report.firewall?.backend || '-' }} ({{ report.firewall?.status }})</div>
            <div class="text-[10px] text-noc-muted">{{ report.pending_packages.length }} updates · {{ report.fim?.paths?.length ?? 0 }} FIM paths</div>
          </div>
        </div>
        <ServerReportCoreSections :report="report" :fmt-bytes="fmtBytes" />
        <ServerReportSecuritySections :report="report" />
      </template>
      <ServerReportIncidentsSection v-else-if="report && reportMode === 'incidents'" :report="report" />
    </div>

    <template #footer>
      <div class="w-full flex flex-wrap items-center justify-between gap-2">
        <div class="text-[10px] text-noc-muted" v-if="report">
          <span v-if="reportMode === 'host'">Host Identity &amp; State · {{ report.services.length }} services, {{ report.listening_ports.length }} ports, {{ report.pending_packages.length }} updates</span>
          <span v-else>Incident History ({{ report.range }}) · {{ report.incidents.length }} incidents recorded</span>
          · Generated {{ parseUtcDate(report.generated_at).toLocaleString() }} by {{ report.generated_by }}
        </div>
        <div class="flex items-center gap-2 ml-auto">
          <NocButton variant="secondary" :disabled="!report" disabled-reason="Report not loaded" @click="handleExportCsv">Export CSV</NocButton>
          <NocButton variant="secondary" :disabled="!report" disabled-reason="Report not loaded" @click="handleSavePdf">Save PDF</NocButton>
          <NocButton variant="primary" @click="$emit('close')">Close</NocButton>
        </div>
      </div>
    </template>
  </NocModal>
</template>

<script setup>
import { parseUtcDate } from '../../utils/formatters'
import { ref, watch } from 'vue'
import { apiFetch } from '../../utils/api'
import { useModalMinimize } from '../../utils/useModalMinimize'
import { exportServerHostReportCsv, printServerHostReportHtml, exportServerIncidentsReportCsv, printServerIncidentsReportHtml } from '../../utils/exportReports'
import ServerReportCoreSections from './ServerReportCoreSections.vue'
import ServerReportSecuritySections from './ServerReportSecuritySections.vue'
import ServerReportIncidentsSection from './ServerReportIncidentsSection.vue'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'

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
</script>
