<template>
  <div class="space-y-4 font-mono">
    <!-- Top 2-Column Row: Real-Time Metrics + 10m Sparklines (Left) & Notes (Right) -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-3">
      <!-- Left: 6 Metric Chips + 2 Interactive 10m Sparklines -->
      <WorkspaceMetricsStrip :server="server" :processes-count="processesCount" />

      <!-- Right: Notes Card -->
      <div class="lg:col-span-5 noc-panel rounded-xl p-3 flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between mb-2">
            <h3 class="text-xs font-bold text-purple-400 uppercase tracking-wider">
              HOST DESCRIPTION &amp; NOTES
            </h3>
            <div class="flex items-center gap-2">
              <button
                type="button"
                @click="openHealthSummary(false)"
                :disabled="isViewer || !server?.id"
                :style="(isViewer || !server?.id) ? 'opacity: 0.38; cursor: not-allowed;' : ''"
                :title="isViewer ? 'Viewer accounts cannot trigger AI analysis' : 'Generate read-only AI health summary for this host'"
                class="px-2 py-1 rounded bg-cyan-900/50 border border-cyan-500/40 text-cyan-200 hover:bg-cyan-800/70 text-[10px] font-bold transition flex items-center gap-1"
                :class="(isViewer || !server?.id) ? '' : 'cursor-pointer'"
              >
                <svg class="w-3 h-3 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
                </svg>
                <span>AI Health Summary</span>
              </button>
              <span class="text-[10px] text-gray-500">Notes</span>
              <button
                v-if="canEditNotes"
                type="button"
                @click="noteModalOpen = true"
                class="inline-flex items-center justify-center rounded border border-purple-700/60 bg-purple-950/50 text-purple-300 hover:bg-purple-900/70 hover:text-white transition cursor-pointer"
                style="width: 26px; height: 26px; min-width: 26px; border-radius: 4px;"
                title="Edit Host Description & Notes"
              >
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                  <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                </svg>
              </button>
            </div>
          </div>
          <p class="text-xs text-gray-300 leading-relaxed whitespace-pre-wrap">
            {{ server?.notes || 'No notes added for this host yet.' }}
          </p>
        </div>
        <div class="mt-3 pt-2 border-t border-cyan-500/10 flex items-center justify-between text-[11px] text-gray-500">
          <span v-if="server?.tags">TAGS: {{ server.tags }}</span>
          <span v-else></span>
        <span class="text-cyan-400 font-semibold">{{ server?.is_isolated_net ? 'Isolated Network' : 'Standard Network' }}</span>
      </div>
      </div>
    </div>

    <!-- Hardware & OS Platform Card -->
    <WorkspaceHardwareCard :server="server" />

    <!-- Partisi Penyimpanan (Disks Table) -->
    <div class="noc-panel rounded-xl p-4">
      <h3 class="text-xs font-bold text-cyan-400 uppercase tracking-wider mb-3">
        {{ t('ws_disk_partitions') }}
      </h3>
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs border-collapse">
          <thead>
            <tr class="border-b border-cyan-500/20 text-gray-400 uppercase font-bold tracking-wider">
              <th class="pb-2">{{ t('ws_col_mount') || 'Mount Point' }}</th>
              <th class="pb-2">{{ t('ws_col_fs') || 'Filesystem' }}</th>
              <th class="pb-2">{{ t('dash_kpi_total') }}</th>
              <th class="pb-2">{{ t('ws_col_used') || 'Used' }}</th>
              <th class="pb-2">{{ t('ws_col_avail') || 'Avail' }}</th>
              <th class="pb-2 min-w-[140px]">{{ t('col_util_pct') || 'Util (%)' }}</th>
              <th class="pb-2 text-right">{{ t('th_disk_io') }}</th>
              <th class="pb-2 text-right">{{ t('th_disk_io_pct') }}</th>
              <th class="pb-2 text-center w-20">{{ t('col_actions') || 'Actions' }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-800/40">
            <tr v-for="(d, idx) in server?.metrics?.disks || []" :key="idx" class="hover:bg-cyan-950/20">
              <td class="py-2.5 text-cyan-300 font-semibold">{{ d.mount || d.mounted_on || '/' }}</td>
              <td class="py-2.5 text-gray-400">{{ d.type || d.filesystem || d.device || '-' }}</td>
              <td class="py-2.5 text-gray-300">{{ formatBytes(d.total_bytes || d.total) }}</td>
              <td class="py-2.5 text-gray-300">{{ formatBytes(d.used_bytes || d.used) }}</td>
              <td class="py-2.5 text-gray-300">{{ formatBytes(d.free_bytes ?? d.free ?? d.avail ?? Math.max((d.total_bytes || d.total || 0) - (d.used_bytes || d.used || 0), 0)) }}</td>
              <td class="py-2.5">
                <div class="flex items-center gap-2">
                  <span :class="getUsageToneClass(d.used_percent || d.percent || d.pct || 0, thresholds.disk_warn, thresholds.disk_average)">
                    {{ (d.used_percent || d.percent || d.pct || 0).toFixed(1) }}%
                  </span>
                  <div class="cyber-bar-track flex-1">
                    <div
                      :class="getBarFillClass(d.used_percent || d.percent || d.pct || 0, 'cyber-bar-fill-cyan', thresholds.disk_warn, thresholds.disk_average)"
                      :style="{ width: `${Math.min(d.used_percent || d.percent || d.pct || 0, 100)}%` }"
                    ></div>
                  </div>
                </div>
              </td>
              <td class="py-2.5 text-right text-gray-300 whitespace-nowrap">
                <span class="text-cyan-300">R: {{ d.read_kb_s ?? 0 }} KB/s</span> · <span class="text-emerald-300">W: {{ d.write_kb_s ?? 0 }} KB/s</span>
              </td>
              <td class="py-2.5 text-right text-gray-300 whitespace-nowrap">{{ (d.io_util ?? 0).toFixed(1) }}%</td>
              <td class="py-2.5 text-center">
                <button
                  type="button"
                  @click="openStorageAnalysis(d.mount || d.mounted_on || '/')"
                  class="inline-flex items-center justify-center rounded border border-cyan-800/60 bg-cyan-950/50 text-cyan-300 hover:bg-cyan-900/70 hover:text-white transition cursor-pointer"
                  style="width: 26px; height: 26px; min-width: 26px; border-radius: 4px;"
                  :title="`Analyze Storage on ${d.mount || d.mounted_on || '/'}`"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
                  </svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Network Configuration & Interface Traffic -->
    <WorkspaceNetworkCard :server="server" />

    <!-- Performance Metric History (2x2 Grid + Network Throughput) -->
    <WorkspacePerfCharts :server-id="server?.id" :server="server" />

    <StorageTriageModal
      :is-open="storageTriageOpen"
      :server-id="server?.id"
      :mount-path="storageTriageMount"
      @close="storageTriageOpen = false"
    />

    <EditNoteModal
      :is-open="noteModalOpen"
      :server="server"
      @close="noteModalOpen = false"
      @updated="onNoteUpdated"
    />

    <AiAdvisoryModal
      :is-open="aiOpen"
      :title="`AI Health Summary: ${server?.hostname || 'Host'}`"
      :loading="aiLoading"
      :error-msg="aiError"
      :analysis="aiAnalysis"
      :meta-label="aiMeta"
      :allow-refresh="!isViewer"
      @close="closeAiModal"
      @refresh="openHealthSummary(true)"
    />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useI18n } from '../../../i18n'
import { formatBytes, getUsageToneClass, getBarFillClass } from '../../../utils/formatters'
import { useThresholds } from '../../../utils/useThresholds'

const { thresholds, loadThresholds } = useThresholds()
onMounted(() => { loadThresholds() })
import { useToast } from '../../../utils/useToast'
import WorkspacePerfCharts from './WorkspacePerfCharts.vue'
import WorkspaceHardwareCard from './WorkspaceHardwareCard.vue'
import WorkspaceNetworkCard from './WorkspaceNetworkCard.vue'
import WorkspaceMetricsStrip from './WorkspaceMetricsStrip.vue'
import StorageTriageModal from '../StorageTriageModal.vue'
import EditNoteModal from '../../assets/modals/EditNoteModal.vue'
import AiAdvisoryModal from '../../common/AiAdvisoryModal.vue'
import { useAiAdvisoryModal } from '../../../utils/useAiAdvisoryModal'

const { t } = useI18n()
const toast = useToast()

const props = defineProps({
  server: { type: Object, default: () => ({}) },
  processesCount: { type: Number, default: 0 },
  isViewer: { type: Boolean, default: false },
  canEditNotes: { type: Boolean, default: false },
})

const emit = defineEmits(['note-updated'])

const storageTriageOpen = ref(false)
const storageTriageMount = ref('/')
const noteModalOpen = ref(false)

function openStorageAnalysis(mount) {
  storageTriageMount.value = mount || '/'
  storageTriageOpen.value = true
}

function onNoteUpdated(msg) {
  toast.success(msg || 'Host notes saved')
  emit('note-updated')
}

const {
  isOpen: aiOpen,
  loading: aiLoading,
  errorMsg: aiError,
  analysis: aiAnalysis,
  metaLabel: aiMeta,
  runRequest: runAiRequest,
  closeModal: closeAiModal,
} = useAiAdvisoryModal()

function openHealthSummary(forceRefresh = false) {
  if (props.isViewer || !props.server?.id) return
  const suffix = forceRefresh ? '?force_refresh=true' : ''
  runAiRequest(`/api/servers/${props.server.id}/ai-health-summary${suffix}`)
}
</script>
