<template>
  <div class="noc-panel rounded-xl p-4 flex flex-col min-h-[520px]">
    <div v-if="!probe" class="flex-1 flex flex-col items-center justify-center text-center py-16 px-4 text-noc-muted text-xs">
      <svg class="w-10 h-10 mb-3 text-noc-border-strong" :class="loading ? 'animate-pulse text-cyan-400' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
        <path d="M22 12h-4l-3 9L9 3l-3 9H2"/>
      </svg>
      <p class="font-semibold text-noc-sub">{{ loading ? 'Loading Endpoints...' : 'No Endpoint Selected' }}</p>
      <p class="mt-1 max-w-xs">{{ loading ? 'Fetching live endpoint status and heartbeat history.' : 'Select an endpoint from the list on the left to inspect its heartbeat timeline, latency chart, and recent check logs.' }}</p>
    </div>

    <template v-else>
      <!-- Header & Direct Controls -->
      <div class="flex flex-wrap items-start justify-between gap-3 pb-3.5 border-b border-noc-border">
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <span class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold uppercase bg-cyan-950/70 text-cyan-300 border border-cyan-700/50">
              {{ probe.probe_type }}
            </span>
            <h3 class="text-base font-bold text-noc-text truncate">{{ probe.name }}</h3>
            <span class="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold uppercase" :class="statusBadgeClass(probe.status)">
              {{ probe.status }}
            </span>
          </div>
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-mono text-noc-muted mt-1">
            <a
              v-if="isWebUrl(probe.target)"
              :href="probe.target"
              target="_blank"
              rel="noopener noreferrer"
              class="text-cyan-300 hover:underline truncate max-w-md"
            >{{ probe.target }}</a>
            <span v-else class="text-noc-sub truncate max-w-md">{{ probe.target }}{{ probe.port ? `:${probe.port}` : '' }}</span>
            <span>·</span>
            <span>{{ probe.server_hostname ? `Host: ${probe.server_hostname}` : 'Standalone' }}</span>
            <span>·</span>
            <span>Every {{ probe.interval_seconds }}s</span>
            <template v-if="probe.ssl_days_remaining !== null && probe.ssl_days_remaining !== undefined">
              <span>·</span>
              <span :class="probe.ssl_days_remaining <= 14 ? 'text-amber-300 font-semibold' : 'text-emerald-300'">
                SSL: {{ probe.ssl_days_remaining }}d left
              </span>
            </template>
          </div>
        </div>

        <div v-if="canManage" class="flex flex-wrap items-center gap-1.5 shrink-0 text-xs">
          <button
            type="button"
            @click="$emit('test', probe)"
            :disabled="testingId === probe.id"
            class="px-2.5 py-1.5 rounded-md bg-cyan-950/60 hover:bg-cyan-900/70 text-cyan-300 border border-cyan-700/60 font-semibold transition cursor-pointer flex items-center gap-1.5 disabled:opacity-38 disabled:cursor-not-allowed"
            :title="testingId === probe.id ? 'Check in progress' : 'Run immediate check'"
          >
            <svg class="w-3.5 h-3.5" :class="testingId === probe.id ? 'animate-spin' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
            <span>{{ testingId === probe.id ? 'Checking...' : 'Check Now' }}</span>
          </button>
          <button
            type="button"
            @click="$emit('toggle', probe)"
            :disabled="togglingId === probe.id"
            class="px-2.5 py-1.5 rounded-md bg-noc-void hover:bg-noc-elevated text-amber-300 border border-noc-border hover:border-amber-600/60 font-semibold transition cursor-pointer flex items-center gap-1.5 disabled:opacity-38 disabled:cursor-not-allowed"
            :title="probe.is_active ? 'Pause monitoring' : 'Resume monitoring'"
          >
            <svg v-if="probe.is_active" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>
            <svg v-else class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg>
            <span>{{ probe.is_active ? 'Pause' : 'Resume' }}</span>
          </button>
          <button
            type="button"
            @click="$emit('edit', probe)"
            class="px-2.5 py-1.5 rounded-md bg-noc-void hover:bg-noc-elevated text-noc-text border border-noc-border hover:border-noc-border-strong font-semibold transition cursor-pointer flex items-center gap-1.5"
            title="Edit endpoint settings"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
            <span>Edit</span>
          </button>
          <button
            type="button"
            @click="$emit('delete', probe)"
            class="px-2.5 py-1.5 rounded-md bg-rose-950/40 hover:bg-rose-900/60 text-rose-300 border border-rose-800/60 font-semibold transition cursor-pointer flex items-center gap-1.5"
            title="Delete endpoint"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>
            <span>Delete</span>
          </button>
        </div>
      </div>

      <!-- Error Strip -->
      <div v-if="probe.last_error && probe.status !== 'up' && probe.is_active" class="mt-3 px-3 py-2 rounded-md bg-rose-950/50 border border-rose-800/70 text-rose-200 text-xs font-mono">
        <span class="font-bold uppercase text-rose-300 mr-1.5">Last Error:</span>{{ probe.last_error }}
      </div>

      <!-- Heartbeat Timeline Bar -->
      <div class="mt-3.5 p-3 rounded-lg bg-noc-void/70 border border-noc-border">
        <div class="flex items-center justify-between text-[11px] font-mono text-noc-muted mb-2">
          <span>Heartbeat History (Last {{ heartbeatSlots.length }} checks)</span>
          <span>{{ probe.last_checked_at ? `Last: ${formatTime(probe.last_checked_at)}` : 'Pending first check' }}</span>
        </div>
        <div class="flex items-center gap-1 h-6">
          <div
            v-for="(slot, idx) in heartbeatSlots"
            :key="idx"
            class="flex-1 h-full rounded-sm transition-transform hover:scale-y-125"
            :class="slotClass(slot)"
            :title="slot ? `${formatTime(slot.checked_at)} · ${String(slot.status).toUpperCase()} · ${slot.latency_ms !== null ? Math.round(slot.latency_ms) + ' ms' : '-'}` : 'No data'"
          ></div>
        </div>
      </div>

      <!-- 4 Metric Cards -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5 mt-3.5 font-mono">
        <div class="p-3 rounded-lg bg-noc-void/70 border border-noc-border">
          <div class="text-[10px] text-noc-muted uppercase font-bold">Response</div>
          <div class="text-base font-black text-noc-text mt-0.5">
            {{ probe.last_latency_ms !== null && probe.last_latency_ms !== undefined ? `${Math.round(probe.last_latency_ms)} ms` : '-' }}
          </div>
        </div>
        <div class="p-3 rounded-lg bg-noc-void/70 border border-noc-border">
          <div class="text-[10px] text-noc-muted uppercase font-bold">Avg Latency</div>
          <div class="text-base font-black text-noc-text mt-0.5">
            {{ avgLatency !== null ? `${Math.round(avgLatency)} ms` : '-' }}
          </div>
        </div>
        <div class="p-3 rounded-lg bg-noc-void/70 border border-noc-border">
          <div class="text-[10px] text-noc-muted uppercase font-bold">Uptime (24h)</div>
          <div class="text-base font-black text-emerald-400 mt-0.5">{{ probe.uptime_24h ?? 100 }}%</div>
        </div>
        <div class="p-3 rounded-lg bg-noc-void/70 border border-noc-border">
          <div class="text-[10px] text-noc-muted uppercase font-bold">Uptime (30d)</div>
          <div class="text-base font-black text-cyan-300 mt-0.5">{{ probe.uptime_30d ?? 100 }}%</div>
        </div>
      </div>

      <!-- Latency Chart -->
      <div class="mt-3.5 p-3 rounded-lg bg-noc-void/70 border border-noc-border">
        <div class="flex items-center justify-between text-[11px] font-mono text-noc-muted mb-1.5">
          <span>Response Time (ms)</span>
          <span v-if="loadingHistory" class="text-cyan-400">Refreshing...</span>
        </div>
        <div v-if="chartPoints.length" class="w-full">
          <svg viewBox="0 0 640 140" class="w-full h-36 overflow-visible" preserveAspectRatio="none">
            <defs>
              <linearGradient id="epLatGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#22d3ee" stop-opacity="0.28" />
                <stop offset="100%" stop-color="#22d3ee" stop-opacity="0.02" />
              </linearGradient>
            </defs>
            <g v-for="tick in yTicks" :key="tick.label">
              <line x1="44" x2="628" :y1="tick.y" :y2="tick.y" stroke="#1e293b" stroke-width="1" stroke-dasharray="3 3" />
              <text x="38" :y="tick.y + 3" text-anchor="end" fill="#64748b" font-size="10">{{ tick.label }}</text>
            </g>
            <polygon v-if="areaPoints" :points="areaPoints" fill="url(#epLatGrad)" />
            <polyline v-if="linePoints" :points="linePoints" fill="none" stroke="#22d3ee" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />
            <circle
              v-for="(pt, idx) in svgCoords"
              :key="idx"
              :cx="pt.x"
              :cy="pt.y"
              r="3"
              :fill="pointColor(pt.status)"
              stroke="#070c18"
              stroke-width="1"
            >
              <title>{{ formatTime(pt.t) }} | {{ String(pt.status || '').toUpperCase() }} | {{ Math.round(pt.lat) }} ms</title>
            </circle>
          </svg>
        </div>
        <div v-else class="text-center py-6 text-xs text-noc-muted font-mono">No check history recorded yet.</div>
      </div>

      <!-- Recent Check Events -->
      <div class="mt-3.5 border border-noc-border rounded-lg overflow-hidden">
        <table class="w-full text-left text-xs font-mono border-collapse">
          <thead>
            <tr class="bg-noc-surface border-b border-noc-border text-noc-muted font-bold">
              <th class="py-2 px-3">{{ t('th_checked_at') }}</th>
              <th class="py-2 px-3">{{ t('th_status') }}</th>
              <th class="py-2 px-3 text-right">{{ t('th_latency') }}</th>
              <th class="py-2 px-3">{{ t('th_http_details') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-noc-border/50">
            <tr v-for="l in paginatedLogs" :key="l.id" class="hover:bg-cyan-950/15">
              <td class="py-1.5 px-3 text-noc-muted whitespace-nowrap">{{ formatTime(l.checked_at) }}</td>
              <td class="py-1.5 px-3 whitespace-nowrap">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase" :class="statusBadgeClass(l.status)">{{ l.status }}</span>
              </td>
              <td class="py-1.5 px-3 text-right text-noc-text whitespace-nowrap">{{ l.latency_ms !== null ? `${Math.round(l.latency_ms)} ms` : '-' }}</td>
              <td class="py-1.5 px-3 text-noc-sub truncate max-w-xs" :title="l.error_message || ''">
                <span v-if="l.status_code" class="text-cyan-300 mr-2">HTTP {{ l.status_code }}</span>
                <span :class="l.error_message ? 'text-rose-300' : 'text-noc-muted'">{{ l.error_message || (l.status === 'up' ? 'OK' : '') }}</span>
              </td>
            </tr>
            <tr v-if="!loadingHistory && logs.length === 0">
              <td colspan="4" class="py-6 text-center text-noc-muted">No recent check events.</td>
            </tr>
          </tbody>
        </table>
      </div>
      <NocTablePagination v-model:page="logPage" v-model:pageSize="logPageSize" :total="logs.length" unitLabel="checks" :pageSizeOptions="[10, 25, 50]" />
    </template>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../i18n'
import { apiFetch } from '../../utils/api'
import { useToast } from '../../utils/useToast'
import { parseUtcDate } from '../../utils/formatters'
import NocTablePagination from '../common/NocTablePagination.vue'

const props = defineProps({
  probe: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  canManage: { type: Boolean, default: false },
  testingId: { type: Number, default: null },
  togglingId: { type: Number, default: null },
})
defineEmits(['test', 'toggle', 'edit', 'delete'])

const { t } = useI18n()
const toast = useToast()
const loadingHistory = ref(false)
const logs = ref([])
const chartPoints = ref([])
const avgLatency = ref(null)
const logPage = ref(1)
const logPageSize = ref(10)

const isWebUrl = (target) => /^https?:\/\//i.test(String(target || ''))
const statusBadgeClass = (st) => {
  if (st === 'up') return 'bg-emerald-950/80 text-emerald-300 border border-emerald-700/60'
  if (st === 'down') return 'bg-rose-950/80 text-rose-300 border border-rose-700/60'
  if (st === 'degraded') return 'bg-amber-950/80 text-amber-300 border border-amber-700/60'
  return 'bg-slate-800 text-slate-400 border border-slate-700'
}
const slotClass = (slot) => {
  if (!slot) return 'bg-noc-elevated/60'
  if (slot.status === 'up') return 'bg-emerald-400'
  if (slot.status === 'degraded') return 'bg-amber-400'
  return 'bg-rose-500'
}

const heartbeatSlots = computed(() => {
  const ordered = [...logs.value].slice(0, 40).reverse()
  const padCount = Math.max(0, 40 - ordered.length)
  return [...Array(padCount).fill(null), ...ordered]
})

const paginatedLogs = computed(() => {
  const size = Number(logPageSize.value) || 10
  const start = (logPage.value - 1) * size
  return logs.value.slice(start, start + size)
})

const PAD_L = 44, PAD_R = 12, PAD_T = 12, PAD_B = 14, W = 640, H = 140
const plotW = W - PAD_L - PAD_R
const plotH = H - PAD_T - PAD_B
const maxLat = computed(() => Math.max(50, ...chartPoints.value.map(c => Number(c.lat || 0))))
const yTicks = computed(() => [
  { y: PAD_T, label: `${Math.round(maxLat.value)}ms` },
  { y: PAD_T + plotH * 0.5, label: `${Math.round(maxLat.value * 0.5)}ms` },
  { y: PAD_T + plotH, label: '0ms' },
])
const svgCoords = computed(() => {
  const pts = chartPoints.value
  if (!pts.length) return []
  const denom = Math.max(1, pts.length - 1)
  return pts.map((c, i) => ({
    x: Number((pts.length === 1 ? PAD_L + plotW / 2 : PAD_L + (i / denom) * plotW).toFixed(1)),
    y: Number((PAD_T + plotH - (Number(c.lat || 0) / maxLat.value) * plotH).toFixed(1)),
    ...c,
  }))
})
const linePoints = computed(() => svgCoords.value.map(p => `${p.x},${p.y}`).join(' '))
const areaPoints = computed(() => {
  if (!svgCoords.value.length) return ''
  const baseY = PAD_T + plotH
  return `${svgCoords.value[0].x},${baseY} ${linePoints.value} ${svgCoords.value[svgCoords.value.length - 1].x},${baseY}`
})
const pointColor = (st) => (st === 'up' ? '#34d399' : st === 'degraded' ? '#fbbf24' : '#fb7185')
const formatTime = (iso) => {
  if (!iso) return '-'
  const d = parseUtcDate(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString()
}

let historySeq = 0
async function fetchHistory(pid) {
  if (!pid) return
  const seq = ++historySeq
  loadingHistory.value = true
  try {
    const res = await apiFetch(`/api/probes/${pid}/history?limit=48`)
    const data = await res.json().catch(() => ({}))
    if (seq !== historySeq) return
    if (!res.ok) throw new Error(data.detail || `Failed to load endpoint history (HTTP ${res.status})`)
    logs.value = data.logs || []
    chartPoints.value = data.chart || [...logs.value].reverse().map(l => ({ t: l.checked_at, lat: l.latency_ms ?? 0, status: l.status }))
    avgLatency.value = data.stats?.avg_latency_ms ?? null
  } catch (err) {
    if (seq !== historySeq) return
    toast.error(err?.message || 'Failed to load endpoint history.')
  } finally {
    if (seq === historySeq) loadingHistory.value = false
  }
}

watch(() => [props.probe?.id, props.probe?.last_checked_at], ([newId], oldVal) => {
  const oldId = oldVal?.[0]
  if (newId !== oldId) logPage.value = 1
  if (newId) fetchHistory(newId)
}, { immediate: true })
</script>
