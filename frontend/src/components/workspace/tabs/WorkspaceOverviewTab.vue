<template>
  <div class="space-y-4 font-mono">
    <!-- Top 2-Column Row: Real-Time Metrics + 10m Sparklines (Left) & Notes (Right) -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-3">
      <!-- Left: 6 Metric Chips + 2 Interactive 10m Sparklines -->
      <div class="lg:col-span-8 space-y-2.5">
        <div class="grid grid-cols-2 sm:grid-cols-3 gap-2">
          <!-- CPU Chip -->
          <div class="hud-tactical-card p-2.5 rounded-lg">
            <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">CPU</div>
            <div class="text-lg font-black text-gray-100 mt-0.5">
              {{ (server?.metrics?.cpu || 0).toFixed(1) }}%
            </div>
            <div class="cyber-bar-track mt-1">
              <div
                :class="(server?.metrics?.cpu || 0) > 80 ? 'cyber-bar-fill-crimson' : (server?.metrics?.cpu || 0) > 60 ? 'cyber-bar-fill-amber' : 'cyber-bar-fill-cyan'"
                :style="{ width: `${Math.min(server?.metrics?.cpu || 0, 100)}%` }"
              ></div>
            </div>
          </div>

          <!-- Load Avg Chip -->
          <div class="hud-tactical-card p-2.5 rounded-lg">
            <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">LOAD AVG</div>
            <div class="text-xs font-bold text-cyan-300 mt-1 truncate">
              {{ (server?.metrics?.load || [0, 0, 0]).map(v => Number(v).toFixed(2)).join(' · ') }}
            </div>
            <div class="text-[10px] text-gray-500 mt-1">1 / 5 / 15m</div>
          </div>

          <!-- RAM Chip -->
          <div class="hud-tactical-card p-2.5 rounded-lg">
            <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">RAM</div>
            <div class="text-sm font-black text-gray-100 mt-0.5 truncate" :title="`${formatBytes(server?.metrics?.mem_used)} / ${formatBytes(server?.metrics?.mem_total)}`">
              {{ formatBytes(server?.metrics?.mem_used) }} <span class="text-[11px] font-normal text-gray-400">/ {{ formatBytes(server?.metrics?.mem_total) }}</span>
            </div>
            <div class="cyber-bar-track mt-1.5">
              <div
                class="cyber-bar-fill-emerald"
                :style="{ width: `${Math.min(((server?.metrics?.mem_used || 0) / (server?.metrics?.mem_total || 1)) * 100, 100)}%` }"
              ></div>
            </div>
          </div>

          <!-- Swap Chip -->
          <div class="hud-tactical-card p-2.5 rounded-lg">
            <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">SWAP</div>
            <div class="text-sm font-black text-gray-100 mt-0.5 truncate" :title="`${formatBytes(server?.metrics?.swap_used)} / ${formatBytes(server?.metrics?.swap_total)}`">
              {{ formatBytes(server?.metrics?.swap_used) }} <span class="text-[11px] font-normal text-gray-400">/ {{ formatBytes(server?.metrics?.swap_total) }}</span>
            </div>
            <div class="cyber-bar-track mt-1.5">
              <div
                class="cyber-bar-fill-cyan"
                :style="{ width: `${Math.min(((server?.metrics?.swap_used || 0) / (server?.metrics?.swap_total || 1)) * 100, 100)}%` }"
              ></div>
            </div>
          </div>

          <!-- Processes Chip -->
          <div class="hud-tactical-card p-2.5 rounded-lg">
            <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">PROCESSES</div>
            <div class="text-lg font-black text-gray-100 mt-0.5">
              {{ server?.metrics?.procs || processesCount || 0 }}
            </div>
            <div class="text-[10px] text-gray-500 mt-0.5">tasks running</div>
          </div>

          <!-- Uptime Chip -->
          <div class="hud-tactical-card p-2.5 rounded-lg">
            <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">UPTIME</div>
            <div class="text-xs font-bold text-emerald-400 mt-1 truncate">
              {{ formatUptime(server?.metrics?.uptime_secs) }}
            </div>
            <div class="text-[10px] text-gray-500 mt-1 truncate">{{ server?.os_label || 'Linux' }}</div>
          </div>
        </div>

        <!-- 10-Min Interactive Sparklines (CPU & RAM) -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div class="hud-tactical-card p-2.5 rounded-lg">
            <div class="flex items-center justify-between text-[10px] text-gray-400 font-bold uppercase tracking-wider mb-1">
              <span>CPU Trend (10m)</span>
              <span class="text-cyan-300">{{ hoverIdx !== null && recentPts[hoverIdx] ? `${Number(recentPts[hoverIdx].cpu || 0).toFixed(1)}%` : `${(server?.metrics?.cpu || 0).toFixed(1)}%` }}</span>
            </div>
            <svg viewBox="0 0 300 30" preserveAspectRatio="none" class="w-full h-7 overflow-visible cursor-crosshair" @mousemove="onSparkHover($event)" @mouseleave="hoverIdx = null">
              <polyline v-if="cpuSparkline" :points="cpuSparkline" fill="none" stroke="#38bdf8" stroke-width="1.8" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
            </svg>
          </div>
          <div class="hud-tactical-card p-2.5 rounded-lg">
            <div class="flex items-center justify-between text-[10px] text-gray-400 font-bold uppercase tracking-wider mb-1">
              <span>RAM Trend (10m)</span>
              <span class="text-emerald-300">{{ hoverIdx !== null && recentPts[hoverIdx] ? `${Number(recentPts[hoverIdx].ram || 0).toFixed(1)}%` : `${ramPctText}%` }}</span>
            </div>
            <svg viewBox="0 0 300 30" preserveAspectRatio="none" class="w-full h-7 overflow-visible cursor-crosshair" @mousemove="onSparkHover($event)" @mouseleave="hoverIdx = null">
              <polyline v-if="ramSparkline" :points="ramSparkline" fill="none" stroke="#34d399" stroke-width="1.8" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
            </svg>
          </div>
        </div>
      </div>

      <!-- Right: Notes Card -->
      <div class="lg:col-span-4 hud-tactical-card rounded-xl p-3.5 flex flex-col justify-between">
        <span class="hud-corner-tr"></span>
        <span class="hud-corner-bl"></span>
        <div>
          <div class="flex items-center justify-between mb-2">
            <h3 class="text-xs font-bold text-purple-400 uppercase tracking-wider">
              HOST DESCRIPTION &amp; NOTES
            </h3>
            <div class="flex items-center gap-2">
              <span class="text-[10px] text-gray-500">OPERATOR MEMO</span>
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
            {{ server?.notes || 'No operational notes attached to this host yet.' }}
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
    <div class="hud-tactical-card rounded-xl p-4">
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>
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
                  <span :class="(d.used_percent || d.percent || d.pct || 0) > 85 ? 'text-rose-400 font-bold' : 'text-emerald-400 font-bold'">
                    {{ (d.used_percent || d.percent || d.pct || 0).toFixed(1) }}%
                  </span>
                  <div class="cyber-bar-track flex-1">
                    <div
                      :class="(d.used_percent || d.percent || d.pct || 0) > 85 ? 'cyber-bar-fill-crimson' : 'cyber-bar-fill-cyan'"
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
    <WorkspacePerfCharts :server-id="server?.id" />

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
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../../i18n'
import { formatBytes, formatUptime } from '../../../utils/formatters'
import { useToast } from '../../../utils/useToast'
import WorkspacePerfCharts from './WorkspacePerfCharts.vue'
import WorkspaceHardwareCard from './WorkspaceHardwareCard.vue'
import WorkspaceNetworkCard from './WorkspaceNetworkCard.vue'
import StorageTriageModal from '../StorageTriageModal.vue'
import EditNoteModal from '../../assets/modals/EditNoteModal.vue'

const { t } = useI18n()
const toast = useToast()

const props = defineProps({
  server: { type: Object, default: () => ({}) },
  processesCount: { type: Number, default: 0 },
  canEditNotes: { type: Boolean, default: false },
})

const emit = defineEmits(['note-updated'])

const storageTriageOpen = ref(false)
const storageTriageMount = ref('/')
const noteModalOpen = ref(false)
const recentPts = ref([])
const hoverIdx = ref(null)

function onSparkHover(ev) {
  const n = recentPts.value.length
  if (n < 2) return
  const rect = ev.currentTarget.getBoundingClientRect()
  const ratio = Math.max(0, Math.min(1, (ev.clientX - rect.left) / Math.max(1, rect.width)))
  hoverIdx.value = Math.round(ratio * (n - 1))
}

async function fetchRecentTrend(sid) {
  if (!sid) return
  try {
    const token = localStorage.getItem('pantau_token') || ''
    const res = await fetch(`/api/servers/${sid}/perf?range=1h`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (res.ok) {
      const data = await res.json()
      const pts = data.points || []
      recentPts.value = pts.slice(-24)
    }
  } catch {}
}

watch(() => props.server?.id, (sid) => {
  if (sid) fetchRecentTrend(sid)
}, { immediate: true })

function buildSparkline(key) {
  const pts = recentPts.value
  if (pts.length < 2) return ''
  const vals = pts.map(p => Number(p?.[key] ?? 0))
  const maxV = Math.max(100, ...vals)
  return vals.map((v, i) => {
    const x = (i / (vals.length - 1)) * 300
    const y = 30 - (Math.min(v, maxV) / maxV) * 28
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')
}

const cpuSparkline = computed(() => buildSparkline('cpu'))
const ramSparkline = computed(() => buildSparkline('mem_pct'))
const ramPctText = computed(() => {
  const tot = props.server?.metrics?.mem_total || 0
  const used = props.server?.metrics?.mem_used || 0
  return tot > 0 ? ((used / tot) * 100).toFixed(1) : '0.0'
})

function openStorageAnalysis(mount) {
  storageTriageMount.value = mount || '/'
  storageTriageOpen.value = true
}

function onNoteUpdated(msg) {
  toast.success(msg || 'Host notes saved')
  emit('note-updated')
}
</script>
