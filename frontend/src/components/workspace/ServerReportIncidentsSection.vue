<template>
  <div class="space-y-3">
    <!-- Incident KPI & Severity Breakdown -->
    <div class="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
      <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-2.5">
        <div class="text-[10px] text-gray-400 uppercase font-bold">Total Incidents</div>
        <div class="text-sm font-black text-cyan-300 mt-0.5">{{ summary.total_incidents ?? 0 }}</div>
        <div class="text-[10px] text-gray-500">MTTR: {{ summary.mttr_minutes != null ? `${summary.mttr_minutes} min` : '-' }}</div>
      </div>
      <div class="bg-noc-void border border-rose-900/40 rounded-lg p-2.5">
        <div class="text-[10px] text-gray-400 uppercase font-bold">Active / Resolved</div>
        <div class="text-sm font-black text-rose-400 mt-0.5">{{ summary.active_incidents ?? 0 }} <span class="text-gray-500">/</span> <span class="text-emerald-400">{{ summary.resolved_incidents ?? 0 }}</span></div>
        <div class="text-[10px] text-gray-500">Period: {{ report.range }}</div>
      </div>
      <div class="bg-noc-void border border-red-900/40 rounded-lg p-2.5">
        <div class="text-[10px] text-gray-400 uppercase font-bold">Danger</div>
        <div class="text-sm font-black text-red-400 mt-0.5">{{ sev.danger ?? 0 }}</div>
        <div class="text-[10px] text-gray-500">System down / critical outage</div>
      </div>
      <div class="bg-noc-void border border-orange-900/40 rounded-lg p-2.5">
        <div class="text-[10px] text-gray-400 uppercase font-bold">Critical</div>
        <div class="text-sm font-black text-orange-400 mt-0.5">{{ sev.critical ?? 0 }}</div>
        <div class="text-[10px] text-gray-500">Service / SSH disruption</div>
      </div>
      <div class="bg-noc-void border border-amber-900/40 rounded-lg p-2.5">
        <div class="text-[10px] text-gray-400 uppercase font-bold">Warning / Info</div>
        <div class="text-sm font-black text-amber-300 mt-0.5">{{ sev.warning ?? 0 }} <span class="text-gray-500">/</span> <span class="text-sky-400">{{ sev.info ?? 0 }}</span></div>
        <div class="text-[10px] text-gray-500">Threshold &amp; notices</div>
      </div>
    </div>

    <!-- Complete Incidents Table -->
    <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-[52vh] overflow-y-auto">
      <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">All Recorded Incidents: {{ report.host.hostname }} ({{ report.incidents.length }})</div>
      <table class="w-full text-left text-[11px]">
        <thead>
          <tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase">
            <th class="py-1.5 px-3">{{ t('col_id') || 'ID' }}</th>
            <th class="py-1.5 px-3">{{ t('col_status') || 'Status' }}</th>
            <th class="py-1.5 px-3">{{ t('col_severity') || 'Severity' }}</th>
            <th class="py-1.5 px-3">{{ t('col_description') || 'Description' }}</th>
            <th class="py-1.5 px-3">{{ t('col_started') || 'Started' }}</th>
            <th class="py-1.5 px-3">{{ t('col_resolved') || 'Resolved' }}</th>
            <th class="py-1.5 px-3">{{ t('col_ack') || 'Acknowledged By' }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/50">
          <tr
            v-for="i in report.incidents"
            :key="i.id"
            @click="store.openIncidentDetail(i, { insideWorkspace: true })"
            class="hover:bg-cyan-950/20 transition-colors cursor-pointer"
          >
            <td class="py-1.5 px-3 text-gray-500">#{{ i.id }}</td>
            <td class="py-1.5 px-3 font-bold" :class="i.status === 'CLOSED' ? 'text-emerald-400' : 'text-rose-400'">{{ i.status }}</td>
            <td class="py-1.5 px-3 text-gray-300">{{ i.severity }}</td>
            <td class="py-1.5 px-3 text-gray-200">{{ i.message }}</td>
            <td class="py-1.5 px-3 text-gray-400 whitespace-nowrap">{{ fmtDt(i.started_at) }}</td>
            <td class="py-1.5 px-3 text-gray-400 whitespace-nowrap">{{ i.resolved_at ? fmtDt(i.resolved_at) : '-' }}</td>
            <td class="py-1.5 px-3 text-gray-400">{{ i.acknowledged_by || '-' }}</td>
          </tr>
          <tr v-if="!report.incidents.length"><td colspan="7" class="py-4 px-3 text-center text-emerald-400">No incidents</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { parseUtcDate } from '../../utils/formatters'
import { computed } from 'vue'
import { useI18n } from '../../i18n'
import { useControlPlaneStore } from '../../stores/controlPlane'

const { t } = useI18n()
const store = useControlPlaneStore()
const props = defineProps({ report: { type: Object, required: true } })
const summary = computed(() => props.report?.incident_summary || {})
const sev = computed(() => summary.value?.severity || {})
const fmtDt = (iso) => (iso ? parseUtcDate(iso).toLocaleString() : '-')
</script>
