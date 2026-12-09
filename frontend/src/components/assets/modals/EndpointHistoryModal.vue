<template>
  <div v-if="probe" class="fixed inset-0 z-[100000] bg-black/75 flex items-center justify-center p-4">
    <div class="noc-panel rounded-lg max-w-4xl w-full max-h-[88vh] flex flex-col shadow-lg border border-slate-700/80 bg-noc-surface text-gray-200 overflow-hidden">
      <div class="flex items-center justify-between border-b border-gray-800 px-5 py-3.5 shrink-0">
        <div>
          <h3 class="text-sm font-bold text-cyan-300 uppercase tracking-wider">Endpoint History &amp; Analytics: {{ detail.name || probe.name }}</h3>
          <p class="text-[11px] text-gray-400 mt-0.5">
            {{ (detail.probe_type || probe.probe_type || '').toUpperCase() }} · {{ detail.target || probe.target }}{{ (detail.port || probe.port) ? `:${detail.port || probe.port}` : '' }}
          </p>
        </div>
        <button type="button" @click="$emit('close')" class="text-gray-400 hover:text-white cursor-pointer p-1" title="Close" aria-label="Close">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>

      <div class="p-5 space-y-4 overflow-y-auto flex-1 text-xs">
        <div v-if="loading" class="text-center py-10 text-cyan-400">Loading probe execution history...</div>
        <template v-else>
          <!-- 4 Mini KPI Cards -->
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <div class="p-3 rounded-lg bg-noc-surface border border-gray-800">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Current Status</div>
              <div class="text-base font-black uppercase mt-0.5" :class="statusColorClass(detail.status || probe.status)">
                {{ detail.status || probe.status || 'unknown' }}
              </div>
            </div>
            <div class="p-3 rounded-lg bg-noc-surface border border-gray-800">
              <div class="text-[10px] text-gray-400 uppercase font-bold">Avg Latency</div>
              <div class="text-base font-black text-gray-100 mt-0.5">
                {{ avgLatency !== null ? `${avgLatency} ms` : '-' }}
              </div>
            </div>
            <div class="p-3 rounded-lg bg-noc-surface border border-gray-800">
              <div class="text-[10px] text-gray-400 uppercase font-bold">24h Uptime</div>
              <div class="text-base font-black text-emerald-400 mt-0.5">
                {{ detail.uptime_24h ?? probe.uptime_24h ?? 100 }}%
              </div>
            </div>
            <div class="p-3 rounded-lg bg-noc-surface border border-gray-800">
              <div class="text-[10px] text-gray-400 uppercase font-bold">30d Uptime</div>
              <div class="text-base font-black text-cyan-300 mt-0.5">
                {{ detail.uptime_30d ?? probe.uptime_30d ?? 100 }}%
              </div>
            </div>
          </div>

          <!-- SVG Latency Line & Area Chart -->
          <div class="p-3.5 rounded-lg bg-noc-surface border border-gray-800">
            <div class="flex items-center justify-between text-[11px] text-gray-400 mb-2">
              <span>Response Latency Trend (Last {{ chartPoints.length }} checks)</span>
              <span class="text-gray-500">Hover points for details</span>
            </div>
            <div v-if="chartPoints.length" class="w-full">
              <svg viewBox="0 0 640 160" class="w-full h-40 overflow-visible" preserveAspectRatio="none">
                <defs>
                  <linearGradient id="probeLatGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stop-color="#22d3ee" stop-opacity="0.30" />
                    <stop offset="100%" stop-color="#22d3ee" stop-opacity="0.02" />
                  </linearGradient>
                </defs>

                <!-- Gridlines & Y-axis labels -->
                <g v-for="tick in yTicks" :key="tick.label">
                  <line x1="46" x2="628" :y1="tick.y" :y2="tick.y" stroke="#1e293b" stroke-width="1" stroke-dasharray="3 3" />
                  <text x="40" :y="tick.y + 3" text-anchor="end" fill="#64748b" font-size="10">{{ tick.label }}</text>
                </g>

                <!-- Area fill & Line -->
                <polygon v-if="areaPoints" :points="areaPoints" fill="url(#probeLatGrad)" />
                <polyline v-if="linePoints" :points="linePoints" fill="none" stroke="#22d3ee" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />

                <!-- Data Points -->
                <circle
                  v-for="(pt, idx) in svgCoords"
                  :key="idx"
                  :cx="pt.x"
                  :cy="pt.y"
                  r="3.2"
                  :fill="pointColor(pt.status)"
                  stroke="#070c18"
                  stroke-width="1.2"
                  class="cursor-pointer"
                >
                  <title>{{ formatTime(pt.t) }} | {{ String(pt.status || '').toUpperCase() }} | {{ Math.round(pt.lat) }} ms</title>
                </circle>
              </svg>
              <div class="flex items-center justify-between text-[10px] text-gray-500 mt-1 px-1">
                <span>{{ formatTime(chartPoints[0]?.t) }}</span>
                <span>{{ formatTime(chartPoints[chartPoints.length - 1]?.t) }}</span>
              </div>
            </div>
            <div v-else class="text-gray-500 text-center py-6">No check history recorded yet.</div>
          </div>

          <!-- Log Table -->
          <div class="overflow-x-auto border border-gray-800 rounded-lg">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="bg-noc-surface border-b border-gray-800 text-gray-400 font-bold">
                  <th class="py-2 px-3">{{ t('th_checked_at') }}</th>
                  <th class="py-2 px-3">{{ t('th_status') }}</th>
                  <th class="py-2 px-3 text-right">{{ t('th_latency') }}</th>
                  <th class="py-2 px-3">{{ t('th_http_details') }}</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-800/50">
                <tr v-for="l in logs" :key="l.id" class="hover:bg-cyan-950/15">
                  <td class="py-1.5 px-3 text-gray-400 whitespace-nowrap">{{ formatTime(l.checked_at) }}</td>
                  <td class="py-1.5 px-3 whitespace-nowrap">
                    <span
                      class="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase"
                      :class="l.status === 'up' ? 'bg-emerald-950/80 text-emerald-300 border border-emerald-700/60' : (l.status === 'degraded' ? 'bg-amber-950/80 text-amber-300 border border-amber-700/60' : 'bg-rose-950/80 text-rose-300 border border-rose-700/60')"
                    >
                      {{ l.status }}
                    </span>
                  </td>
                  <td class="py-1.5 px-3 text-right text-gray-200 whitespace-nowrap">{{ l.latency_ms !== null ? `${Math.round(l.latency_ms)} ms` : '-' }}</td>
                  <td class="py-1.5 px-3 text-gray-300">
                    <span v-if="l.status_code" class="text-cyan-300 mr-2">HTTP {{ l.status_code }}</span>
                    <span :class="l.error_message ? 'text-rose-300' : 'text-gray-400'">{{ l.error_message || (l.status === 'up' ? 'OK' : '') }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </div>

      <div class="flex justify-end px-5 py-3 border-t border-gray-800 bg-noc-surface/80 shrink-0 text-xs">
        <button type="button" @click="$emit('close')" class="px-4 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-200 font-bold cursor-pointer">Close</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { parseUtcDate } from '../../../utils/formatters'
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../../i18n'
import { apiFetch } from '../../../utils/api'
import { useModalEsc } from '../../../utils/useModalEsc'

const props = defineProps({ probe: { type: Object, default: null } })
const emit = defineEmits(['close'])
const { t } = useI18n()

const loading = ref(false)
const logs = ref([])
const chartPoints = ref([])
const detail = ref({})
const avgLatency = ref(null)

const PAD_L = 46
const PAD_R = 12
const PAD_T = 14
const PAD_B = 18
const W = 640
const H = 160
const plotW = W - PAD_L - PAD_R
const plotH = H - PAD_T - PAD_B

const maxLat = computed(() => Math.max(50, ...chartPoints.value.map(c => Number(c.lat || 0))))

const yTicks = computed(() => {
  const m = maxLat.value
  return [
    { y: PAD_T, label: `${Math.round(m)}ms` },
    { y: PAD_T + plotH * 0.5, label: `${Math.round(m * 0.5)}ms` },
    { y: PAD_T + plotH, label: '0ms' },
  ]
})

const svgCoords = computed(() => {
  const pts = chartPoints.value
  if (!pts.length) return []
  const denom = Math.max(1, pts.length - 1)
  return pts.map((c, i) => {
    const x = pts.length === 1 ? PAD_L + plotW / 2 : PAD_L + (i / denom) * plotW
    const y = PAD_T + plotH - (Number(c.lat || 0) / maxLat.value) * plotH
    return { x: Number(x.toFixed(1)), y: Number(y.toFixed(1)), ...c }
  })
})

const linePoints = computed(() => svgCoords.value.map(p => `${p.x},${p.y}`).join(' '))

const areaPoints = computed(() => {
  const coords = svgCoords.value
  if (!coords.length) return ''
  const baseY = PAD_T + plotH
  return `${coords[0].x},${baseY} ${linePoints.value} ${coords[coords.length - 1].x},${baseY}`
})

function pointColor(st) {
  if (st === 'up') return '#34d399'
  if (st === 'degraded') return '#fbbf24'
  return '#fb7185'
}

function statusColorClass(st) {
  if (st === 'up') return 'text-emerald-400'
  if (st === 'down') return 'text-rose-400'
  if (st === 'degraded') return 'text-amber-400'
  return 'text-gray-400'
}

function formatTime(iso) {
  if (!iso) return '-'
  const d = parseUtcDate(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString()
}

watch(() => props.probe, async (p) => {
  if (!p) return
  loading.value = true
  detail.value = p
  try {
    const res = await apiFetch(`/api/probes/${p.id}/history?limit=60`)
    const data = await res.json().catch(() => ({}))
    logs.value = data.logs || []
    chartPoints.value = data.chart || [...logs.value].reverse().map(l => ({
      t: l.checked_at,
      lat: l.latency_ms ?? 0,
      status: l.status,
    }))
    if (data.probe) detail.value = data.probe
    avgLatency.value = data.stats?.avg_latency_ms ?? null
  } catch {
    logs.value = []
    chartPoints.value = []
    avgLatency.value = null
  } finally {
    loading.value = false
  }
}, { immediate: true })

useModalEsc(() => Boolean(props.probe), () => emit('close'))
</script>
