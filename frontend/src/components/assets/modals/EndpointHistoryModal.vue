<template>
  <NocModal
    :open="Boolean(probe)"
    :title="probe ? `Endpoint History & Analytics: ${detail.name || probe.name}` : ''"
    :subtitle="probe ? `${(detail.probe_type || probe.probe_type || '').toUpperCase()} · ${detail.target || probe.target}${(detail.port || probe.port) ? `:${detail.port || probe.port}` : ''}` : ''"
    size="xl"
    z-index-class="z-[100000]"
    @close="$emit('close')"
  >
    <div v-if="probe" class="space-y-4 text-xs">
      <div v-if="loading" class="text-center py-10 text-noc-accent">Loading check history...</div>
      <template v-else>
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <div class="p-3 rounded-lg bg-noc-surface border border-noc-border">
            <div class="text-[10px] text-noc-muted uppercase font-bold">Current Status</div>
            <div class="text-base font-black uppercase mt-0.5" :class="statusColorClass(detail.status || probe.status)">
              {{ detail.status || probe.status || 'unknown' }}
            </div>
          </div>
          <div class="p-3 rounded-lg bg-noc-surface border border-noc-border">
            <div class="text-[10px] text-noc-muted uppercase font-bold">Avg Latency</div>
            <div class="text-base font-black text-noc-text mt-0.5">
              {{ avgLatency !== null ? `${avgLatency} ms` : '-' }}
            </div>
          </div>
          <div class="p-3 rounded-lg bg-noc-surface border border-noc-border">
            <div class="text-[10px] text-noc-muted uppercase font-bold">24h Uptime</div>
            <div class="text-base font-black text-[var(--status-ok-text)] mt-0.5">
              {{ detail.uptime_24h ?? probe.uptime_24h ?? 100 }}%
            </div>
          </div>
          <div class="p-3 rounded-lg bg-noc-surface border border-noc-border">
            <div class="text-[10px] text-noc-muted uppercase font-bold">30d Uptime</div>
            <div class="text-base font-black text-noc-accent mt-0.5">
              {{ detail.uptime_30d ?? probe.uptime_30d ?? 100 }}%
            </div>
          </div>
        </div>

        <div class="p-3.5 rounded-lg bg-noc-surface border border-noc-border">
          <div class="flex items-center justify-between text-[11px] text-noc-muted mb-2">
            <span>Latency (Last {{ chartPoints.length }} checks)</span>
            <span>Hover points for details</span>
          </div>
          <div v-if="chartPoints.length" class="w-full">
            <svg viewBox="0 0 640 160" class="w-full h-40 overflow-visible" preserveAspectRatio="none">
              <defs>
                <linearGradient id="probeLatGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#22d3ee" stop-opacity="0.30" />
                  <stop offset="100%" stop-color="#22d3ee" stop-opacity="0.02" />
                </linearGradient>
              </defs>

              <g v-for="tick in yTicks" :key="tick.label">
                <line x1="46" x2="628" :y1="tick.y" :y2="tick.y" stroke="#1e293b" stroke-width="1" stroke-dasharray="3 3" />
                <text x="40" :y="tick.y + 3" text-anchor="end" fill="#64748b" font-size="10">{{ tick.label }}</text>
              </g>

              <polygon v-if="areaPoints" :points="areaPoints" fill="url(#probeLatGrad)" />
              <polyline v-if="linePoints" :points="linePoints" fill="none" stroke="#22d3ee" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />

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
            <div class="flex items-center justify-between text-[10px] text-noc-muted mt-1 px-1">
              <span>{{ formatTime(chartPoints[0]?.t) }}</span>
              <span>{{ formatTime(chartPoints[chartPoints.length - 1]?.t) }}</span>
            </div>
          </div>
          <div v-else class="text-noc-muted text-center py-6">No check history recorded yet.</div>
        </div>

        <div class="overflow-x-auto border border-noc-border rounded-lg">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="bg-noc-surface border-b border-noc-border text-noc-muted font-bold">
                <th class="py-2 px-3">{{ t('th_checked_at') }}</th>
                <th class="py-2 px-3">{{ t('th_status') }}</th>
                <th class="py-2 px-3 text-right">{{ t('th_latency') }}</th>
                <th class="py-2 px-3">{{ t('th_http_details') }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-noc-border/60">
              <tr v-for="l in logs" :key="l.id" class="hover:bg-noc-card-hover/40">
                <td class="py-1.5 px-3 text-noc-muted whitespace-nowrap">{{ formatTime(l.checked_at) }}</td>
                <td class="py-1.5 px-3 whitespace-nowrap">
                  <NocBadge :variant="l.status === 'up' ? 'ok' : (l.status === 'degraded' ? 'warning' : 'danger')" dot class="uppercase">
                    {{ l.status }}
                  </NocBadge>
                </td>
                <td class="py-1.5 px-3 text-right text-noc-text whitespace-nowrap">{{ l.latency_ms !== null ? `${Math.round(l.latency_ms)} ms` : '-' }}</td>
                <td class="py-1.5 px-3 text-noc-sub">
                  <span v-if="l.status_code" class="text-noc-accent mr-2">HTTP {{ l.status_code }}</span>
                  <span :class="l.error_message ? 'text-[var(--status-danger-text)]' : 'text-noc-muted'">{{ l.error_message || (l.status === 'up' ? 'OK' : '') }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">Close</NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { parseUtcDate } from '../../../utils/formatters'
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../../i18n'
import { apiFetch } from '../../../utils/api'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'
import NocBadge from '../../common/NocBadge.vue'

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
  if (st === 'up') return 'text-[var(--status-ok-text)]'
  if (st === 'down') return 'text-[var(--status-danger-text)]'
  if (st === 'degraded') return 'text-[var(--status-warn-text)]'
  return 'text-noc-muted'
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
</script>
