<template>
  <div class="hud-tactical-card rounded-xl p-4 font-mono space-y-3">
    <span class="hud-corner-tr"></span>
    <span class="hud-corner-bl"></span>

    <div class="flex items-center justify-between flex-wrap gap-2 border-b border-cyan-500/20 pb-2">
      <div class="flex items-center gap-2.5">
        <h3 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">Performance Metric History</h3>
        <span v-if="loading" class="inline-flex items-center gap-1.5 text-[11px] text-cyan-300">
          <svg class="w-3 h-3 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
          </svg>
          <span>Loading...</span>
        </span>
      </div>
      <div class="flex items-center gap-1">
        <button
          v-for="r in PERF_RANGES"
          :key="r.id"
          type="button"
          @click="selectedRange = r.id"
          class="px-2 py-0.5 rounded text-[11px] font-bold border transition cursor-pointer"
          :class="selectedRange === r.id
            ? 'bg-cyan-950 text-cyan-300 border-cyan-500/60'
            : 'bg-gray-900/60 text-gray-400 border-gray-800 hover:text-gray-200'"
        >
          {{ r.label }}
        </button>
      </div>
    </div>

    <div v-if="loading && points.length === 0" class="text-xs text-gray-400 py-8 text-center">
      Loading telemetry history...
    </div>
    <div v-else-if="points.length < 2" class="text-xs text-gray-500 py-8 text-center">
      Not enough telemetry snapshots collected for this time range yet.
    </div>
    <div v-else class="space-y-3" :class="loading ? 'opacity-65 transition-opacity' : ''">
      <!-- 2x2 Symmetrical Grid: CPU, Memory, Disk, Load Average -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div
          v-for="cfg in PERF_CHARTS"
          :key="cfg.key"
          class="bg-[#050811] border border-cyan-900/40 rounded-lg p-3 relative select-none"
        >
          <div class="flex items-center justify-between mb-1.5 text-[11px]">
            <span class="font-bold text-gray-300">{{ cfg.title }}</span>
            <span class="font-bold" :style="{ color: cfg.color }">
              {{ hoveredIdx !== null && points[hoveredIdx]?.[cfg.key] != null
                ? formatVal(points[hoveredIdx][cfg.key], cfg.unit)
                : formatVal(latestVal(cfg.key), cfg.unit) }}
            </span>
          </div>
          <svg
            viewBox="0 0 360 88"
            preserveAspectRatio="none"
            class="w-full h-[88px] overflow-visible cursor-crosshair"
            @mousemove="onHover($event)"
            @mouseleave="hoveredIdx = null"
          >
            <defs>
              <linearGradient :id="`grad-${cfg.key}`" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" :stop-color="cfg.color" stop-opacity="0.32" />
                <stop offset="100%" :stop-color="cfg.color" stop-opacity="0.02" />
              </linearGradient>
            </defs>
            <line x1="0" y1="22" x2="360" y2="22" stroke="rgba(148,163,184,0.1)" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" />
            <line x1="0" y1="44" x2="360" y2="44" stroke="rgba(148,163,184,0.1)" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" />
            <line x1="0" y1="66" x2="360" y2="66" stroke="rgba(148,163,184,0.1)" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" />
            <path :d="buildAreaPath(cfg.key, cfg.fixedMax)" :fill="`url(#grad-${cfg.key})`" />
            <path :d="buildLinePath(cfg.key, cfg.fixedMax)" fill="none" :stroke="cfg.color" stroke-width="1.8" vector-effect="non-scaling-stroke" />
            <line
              v-if="hoveredIdx !== null"
              :x1="xAt(hoveredIdx)"
              y1="0"
              :x2="xAt(hoveredIdx)"
              y2="84"
              stroke="rgba(226,232,240,0.45)"
              stroke-dasharray="2 2"
              vector-effect="non-scaling-stroke"
            />
            <circle
              v-if="hoveredIdx !== null && points[hoveredIdx]?.[cfg.key] != null"
              :cx="xAt(hoveredIdx)"
              :cy="yAt(points[hoveredIdx][cfg.key], cfg.key, cfg.fixedMax)"
              r="3.2"
              :fill="cfg.color"
              stroke="#050811"
              stroke-width="1.5"
            />
          </svg>
          <div class="flex justify-between text-[10px] text-gray-500 mt-1">
            <span>{{ fmtTime(points[0]?.t) }}</span>
            <span v-if="hoveredIdx !== null" class="text-cyan-300">{{ fmtTime(points[hoveredIdx]?.t) }}</span>
            <span>{{ fmtTime(points[points.length - 1]?.t) }}</span>
          </div>
        </div>
      </div>

      <!-- Standalone Network Throughput Card -->
      <div class="bg-[#050811] border border-cyan-900/40 rounded-lg p-3 relative select-none">
        <div class="flex items-center justify-between mb-1.5 text-[11px] flex-wrap gap-2">
          <span class="font-bold text-gray-300">Network Throughput (RX / TX)</span>
          <div class="flex items-center gap-3 text-[11px]">
            <span class="text-cyan-300 font-bold">
              RX: {{ formatBps(hoveredIdx !== null ? points[hoveredIdx]?.net_rx : latestVal('net_rx')) }}
            </span>
            <span class="text-emerald-400 font-bold">
              TX: {{ formatBps(hoveredIdx !== null ? points[hoveredIdx]?.net_tx : latestVal('net_tx')) }}
            </span>
          </div>
        </div>
        <svg
          viewBox="0 0 720 76"
          preserveAspectRatio="none"
          class="w-full h-[76px] overflow-visible cursor-crosshair"
          @mousemove="onHover($event, 720)"
          @mouseleave="hoveredIdx = null"
        >
          <line x1="0" y1="38" x2="720" y2="38" stroke="rgba(148,163,184,0.1)" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" />
          <path :d="buildLinePath('net_rx', null, 720, 72)" fill="none" stroke="#38bdf8" stroke-width="1.6" vector-effect="non-scaling-stroke" />
          <path :d="buildLinePath('net_tx', null, 720, 72)" fill="none" stroke="#10b981" stroke-width="1.6" vector-effect="non-scaling-stroke" />
          <line
            v-if="hoveredIdx !== null"
            :x1="xAt(hoveredIdx, 720)"
            y1="0"
            :x2="xAt(hoveredIdx, 720)"
            y2="72"
            stroke="rgba(226,232,240,0.45)"
            stroke-dasharray="2 2"
            vector-effect="non-scaling-stroke"
          />
        </svg>
      </div>
    </div>
  </div>
</template>

<script setup>
import { usePerfCharts, PERF_RANGES, PERF_CHARTS } from '../../../utils/usePerfCharts'

const props = defineProps({
  serverId: { type: [Number, String], default: null },
})

const {
  selectedRange, points, loading, hoveredIdx,
  latestVal, xAt, yAt, buildLinePath, buildAreaPath, onHover, formatVal, formatBps, fmtTime,
} = usePerfCharts(props)
</script>
