<template>
  <div class="bg-noc-void border border-cyan-900/40 rounded-lg p-3 relative select-none flex flex-col">
    <!-- Card Header -->
    <div class="flex items-center justify-between gap-2 mb-2 min-h-[22px]">
      <div class="flex items-center gap-2 min-w-0">
        <span class="text-[11px] font-bold text-gray-200 tracking-wide truncate">{{ title }}</span>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <slot name="header-right" />
        <span v-if="capacity" class="text-[10px] font-bold px-1.5 py-0.5 rounded bg-cyan-950/60 text-cyan-300 border border-cyan-800/50">
          {{ capacity }}
        </span>
      </div>
    </div>

    <!-- Empty State -->
    <div v-if="!points || points.length === 0" class="flex-1 min-h-[140px] flex items-center justify-center text-[11px] text-gray-500">
      Not enough telemetry snapshots collected yet.
    </div>

    <!-- SVG Chart + Floating Tooltip -->
    <div v-else class="relative w-full" ref="boxRef" @mousemove="onMouseMove" @mouseleave="hoveredIdx = null">
      <svg :viewBox="`0 0 ${W} ${H}`" class="w-full h-auto block overflow-visible cursor-crosshair">
        <defs>
          <linearGradient v-for="s in visibleSeries" :key="`g-${s.id}`" :id="gradId(s.id)" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" :stop-color="s.color" stop-opacity="0.24" />
            <stop offset="75%" :stop-color="s.color" stop-opacity="0.04" />
            <stop offset="100%" :stop-color="s.color" stop-opacity="0" />
          </linearGradient>
        </defs>

        <!-- Y-Axis Gridlines & Labels -->
        <g v-for="tk in yTicks" :key="`yt-${tk}`">
          <line :x1="PL" :y1="yOf(tk)" :x2="W - PR" :y2="yOf(tk)" stroke="rgba(148,163,184,0.12)" stroke-dasharray="3 3" />
          <text :x="PL - 6" :y="yOf(tk) + 3" text-anchor="end" font-size="9.5" fill="#64748b" class="font-mono">
            {{ fmtVal(tk, true) }}
          </text>
        </g>

        <!-- X-Axis Baseline & Time Ticks -->
        <line :x1="PL" :y1="PT + ih" :x2="W - PR" :y2="PT + ih" stroke="rgba(148,163,184,0.22)" />
        <g v-for="xt in xTicks" :key="`xt-${xt.idx}`">
          <line :x1="xt.x" :y1="PT + ih" :x2="xt.x" :y2="PT + ih + 3" stroke="rgba(148,163,184,0.35)" />
          <text :x="xt.x" :y="H - 5" :text-anchor="xt.anchor" font-size="9.5" fill="#64748b" class="font-mono">
            {{ xt.label }}
          </text>
        </g>

        <!-- Area Fills & Smooth Spline Curves -->
        <template v-for="sr in renderedSeries" :key="sr.series.id">
          <path v-if="sr.areaPath" :d="sr.areaPath" :fill="`url(#${gradId(sr.series.id)})`" />
          <path v-if="sr.linePath" :d="sr.linePath" fill="none" :stroke="sr.series.color" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
        </template>

        <!-- Hover Crosshair & Active Dots -->
        <template v-if="hoveredIdx !== null && points[hoveredIdx]">
          <line
            :x1="xOf(points[hoveredIdx].t)"
            :y1="PT"
            :x2="xOf(points[hoveredIdx].t)"
            :y2="PT + ih"
            stroke="rgba(56,189,248,0.5)"
            stroke-dasharray="2 2"
          />
          <template v-for="sr in renderedSeries" :key="`dot-${sr.series.id}`">
            <circle
              v-if="sr.vals[hoveredIdx] != null"
              :cx="xOf(points[hoveredIdx].t)"
              :cy="yOf(sr.vals[hoveredIdx])"
              r="6.5"
              :fill="sr.series.color"
              fill-opacity="0.22"
            />
            <circle
              v-if="sr.vals[hoveredIdx] != null"
              :cx="xOf(points[hoveredIdx].t)"
              :cy="yOf(sr.vals[hoveredIdx])"
              r="3.5"
              :fill="sr.series.color"
              stroke="#0f172a"
              stroke-width="1.8"
            />
          </template>
        </template>
      </svg>

      <!-- Floating Interactive Tooltip -->
      <div
        v-if="hoveredIdx !== null && points[hoveredIdx]"
        class="pointer-events-none absolute z-30 bg-noc-card/95 border border-gray-600/80 rounded-md px-2.5 py-1.5 shadow-2xl text-[10.5px] font-mono backdrop-blur-sm whitespace-nowrap"
        :style="tooltipStyle"
      >
        <div class="text-gray-400 text-[10px] mb-0.5">{{ fmtFullTime(points[hoveredIdx].t) }}</div>
        <div v-for="sr in renderedSeries" :key="`tip-${sr.series.id}`" class="flex items-center gap-1.5 py-0.2">
          <span class="w-2 h-2 rounded-full shrink-0" :style="{ backgroundColor: sr.series.color }"></span>
          <span class="text-gray-200">{{ sr.series.name }}:</span>
          <span class="font-bold text-white">{{ sr.vals[hoveredIdx] != null ? fmtVal(sr.vals[hoveredIdx]) : '-' }}</span>
        </div>
      </div>
    </div>

    <!-- Centered Compact Interactive Legend -->
    <div v-if="showLegend && points && points.length >= 2" class="mt-2 pt-2 border-t border-gray-800/60 flex flex-wrap items-center justify-center gap-2 text-[10.5px]">
      <button
        v-for="st in seriesStats"
        :key="`leg-${st.id}`"
        type="button"
        @click="toggleSeries(st.id)"
        class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded border transition cursor-pointer"
        :class="hiddenIds[st.id]
          ? 'bg-gray-900/40 border-gray-800 text-gray-500 opacity-50'
          : 'bg-noc-surface border-gray-800/90 text-gray-300 hover:border-cyan-500/50'"
        title="Click to toggle series visibility"
      >
        <span class="w-2 h-2 rounded-full shrink-0" :style="{ backgroundColor: st.color }"></span>
        <span class="text-gray-300">{{ st.name }}</span>
        <span class="font-bold" :style="{ color: st.color }">{{ st.cur }}</span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, reactive } from 'vue'
import { buildSmoothSpline, computeNiceScale, formatChartVal, fmtChartFullTime, findNearestPointIndex, buildChartXTicks } from '../../../utils/usePerfCharts'

const props = defineProps({
  title: { type: String, required: true },
  capacity: { type: String, default: '' },
  points: { type: Array, default: () => [] },
  series: { type: Array, default: () => [] },
  unit: { type: String, default: '%' },
  fixedMax: { type: Number, default: null },
  wide: { type: Boolean, default: false },
  showLegend: { type: Boolean, default: false },
})

const uid = Math.random().toString(36).slice(2, 7)
const gradId = (id) => `noc-grad-${uid}-${String(id).replace(/[^a-zA-Z0-9]/g, '_')}`

const W = computed(() => (props.wide ? 880 : 440))
const H = computed(() => (props.wide ? 180 : 160))
const PL = computed(() => (props.unit === 'rate' ? 58 : 40))
const PR = 12
const PT = 10
const PB = 20
const iw = computed(() => W.value - PL.value - PR)
const ih = computed(() => H.value - PT - PB)

const hiddenIds = reactive({})
const hoveredIdx = ref(null)
const hoverRatio = ref(0.5)
const boxRef = ref(null)

function toggleSeries(id) {
  hiddenIds[id] = !hiddenIds[id]
}

const visibleSeries = computed(() => props.series.filter((s) => !hiddenIds[s.id]))

const scale = computed(() => {
  if (props.fixedMax != null) {
    const m = props.fixedMax
    return { yMax: m, yTicks: [0, m * 0.25, m * 0.5, m * 0.75, m] }
  }
  let maxVal = 0
  for (const s of visibleSeries.value) {
    for (const p of props.points) {
      const v = s.getValue(p)
      if (v != null && !Number.isNaN(v) && v > maxVal) maxVal = v
    }
  }
  return computeNiceScale(maxVal, props.unit)
})

const yTicks = computed(() => scale.value.yTicks)
const yMax = computed(() => scale.value.yMax)

const t0 = computed(() => props.points[0]?.t || 0)
const t1 = computed(() => props.points[props.points.length - 1]?.t || t0.value)

const xOf = (t) => (t1.value <= t0.value ? PL.value + iw.value / 2 : PL.value + ((t - t0.value) / (t1.value - t0.value)) * iw.value)
const yOf = (v) => PT + ih.value - (Math.max(0, Math.min(Number(v || 0), yMax.value)) / yMax.value) * ih.value

const xTicks = computed(() => buildChartXTicks(props.points, t0.value, t1.value, xOf))

const renderedSeries = computed(() => {
  const baseY = PT + ih.value
  return visibleSeries.value.map((s) => {
    const vals = props.points.map((p) => {
      const v = s.getValue(p)
      return v != null && !Number.isNaN(v) ? Number(v) : null
    })
    const ptsList = []
    vals.forEach((v, idx) => {
      if (v != null) ptsList.push({ x: xOf(props.points[idx].t), y: yOf(v) })
    })
    const linePath = buildSmoothSpline(ptsList)
    const areaPath = linePath && ptsList.length > 1
      ? `${linePath} L ${ptsList[ptsList.length - 1].x.toFixed(1)} ${baseY.toFixed(1)} L ${ptsList[0].x.toFixed(1)} ${baseY.toFixed(1)} Z`
      : ''
    return { series: s, vals, linePath, areaPath }
  })
})

const seriesStats = computed(() => props.series.map((s) => {
  const nums = props.points.map((p) => s.getValue(p)).filter((v) => v != null && !Number.isNaN(v)).map(Number)
  if (!nums.length) return { id: s.id, name: s.name, color: s.color, cur: '-', avg: '-', max: '-' }
  const cur = nums[nums.length - 1]
  const avg = nums.reduce((a, b) => a + b, 0) / nums.length
  const max = Math.max(...nums)
  return { id: s.id, name: s.name, color: s.color, cur: fmtVal(cur), avg: fmtVal(avg), max: fmtVal(max) }
}))

const fmtVal = (v, compact = false) => formatChartVal(v, props.unit, compact)
const fmtFullTime = fmtChartFullTime

function onMouseMove(ev) {
  const rect = ev.currentTarget.getBoundingClientRect()
  if (!rect.width || props.points.length === 0) return
  if (props.points.length === 1) { hoveredIdx.value = 0; return }
  const relX = ev.clientX - rect.left
  const leftFrac = PL.value / W.value
  const rightFrac = (W.value - PR) / W.value
  const ratio = Math.max(0, Math.min(1, (relX / rect.width - leftFrac) / Math.max(0.01, rightFrac - leftFrac)))
  hoverRatio.value = ratio
  hoveredIdx.value = findNearestPointIndex(props.points, t0.value + ratio * (t1.value - t0.value))
}

const tooltipStyle = computed(() => {
  const idx = hoveredIdx.value
  const pt = idx !== null ? props.points[idx] : null
  const xPct = Math.max(14, Math.min(86, (xOf(pt?.t || t0.value) / W.value) * 100))
  const firstVal = idx !== null ? renderedSeries.value.find((sr) => sr.vals[idx] != null)?.vals[idx] : null
  const yPct = firstVal != null ? (yOf(firstVal) / H.value) * 100 : 35
  if (yPct < 36) {
    return { left: `${xPct.toFixed(1)}%`, top: `${Math.min(72, yPct + 8).toFixed(1)}%`, transform: 'translateX(-50%)' }
  }
  return { left: `${xPct.toFixed(1)}%`, top: `${Math.max(2, yPct - 6).toFixed(1)}%`, transform: 'translate(-50%, -100%)' }
})
</script>
