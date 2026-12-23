<template>
  <div class="dash-kpi-grid">
    <!-- KARTU 1: ASSET STATUS -->
    <div
      id="kpi-card-total"
      class="noc-panel p-3.5 px-4 rounded-lg flex flex-col justify-between"
    >
      <button
        type="button"
        @click="$emit('nav', 'assets')"
        class="w-full text-left group cursor-pointer focus:outline-none"
        :title="t('dash_open_assets')"
      >
        <div class="flex items-center justify-between mb-1.5">
          <div class="text-xs font-semibold uppercase tracking-wide text-noc-muted flex items-center gap-2 whitespace-nowrap">
            <svg class="w-3.5 h-3.5 shrink-0 text-noc-accent" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
              <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
              <line x1="6" y1="6" x2="6.01" y2="6"/>
              <line x1="6" y1="18" x2="6.01" y2="18"/>
            </svg>
            <span>{{ t('dash_kpi_total_servers').toUpperCase() }}</span>
          </div>
          <svg class="w-3.5 h-3.5 text-noc-muted group-hover:text-noc-accent transition shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>
          </svg>
        </div>

        <div class="flex items-center justify-between gap-2 flex-wrap">
          <div class="flex items-baseline gap-1.5 font-mono shrink-0">
            <span class="text-2xl font-black text-noc-text leading-none tracking-tight">{{ totalServers }}</span>
            <span class="text-[11px] font-bold uppercase tracking-wider text-noc-accent">{{ t('dash_kpi_host') }}</span>
          </div>
          <div class="flex items-center gap-1.5 font-mono text-xs shrink-0 whitespace-nowrap">
            <span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded font-bold whitespace-nowrap shrink-0 border" style="background-color: var(--status-ok-bg); color: var(--status-ok-text); border-color: var(--status-ok-border);">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0"></span>
              <span>{{ upCount }} {{ t('dash_kpi_up').toUpperCase() }}</span>
            </span>
            <span
              class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded font-bold whitespace-nowrap shrink-0 border"
              :style="downCount > 0 ? 'background-color: var(--status-danger-bg); color: var(--status-danger-text); border-color: var(--status-danger-border);' : 'background-color: var(--status-neutral-bg); color: var(--status-neutral-text); border-color: var(--status-neutral-border);'"
            >
              <span class="w-1.5 h-1.5 rounded-full shrink-0" :class="downCount > 0 ? 'bg-rose-400' : 'bg-gray-500'"></span>
              <span>{{ downCount }} {{ t('dash_kpi_down').toUpperCase() }}</span>
            </span>
          </div>
        </div>
      </button>

      <!-- Endpoints & Network Devices Quick Summary -->
      <div class="mt-2.5 pt-2 border-t border-noc-border/60 grid grid-cols-2 gap-2 text-[11px] font-mono">
        <button
          type="button"
          @click="navToCategory('endpoints')"
          class="flex items-center justify-between px-2 py-1 rounded bg-noc-void/70 border border-noc-border hover:border-cyan-500/60 transition cursor-pointer text-left"
          title="Open Asset Inventory -> Endpoints"
        >
          <span class="text-noc-muted font-semibold">Endpoints</span>
          <span class="font-bold" :class="endpointSummary.down > 0 ? 'text-rose-400' : 'text-emerald-400'">
            {{ endpointSummary.up || 0 }}/{{ endpointSummary.total || 0 }}
          </span>
        </button>
        <button
          type="button"
          @click="navToCategory('network')"
          class="flex items-center justify-between px-2 py-1 rounded bg-noc-void/70 border border-noc-border hover:border-cyan-500/60 transition cursor-pointer text-left"
          title="Open Asset Inventory -> Network Devices"
        >
          <span class="text-noc-muted font-semibold">Network</span>
          <span class="font-bold" :class="networkSummary.down > 0 ? 'text-rose-400' : (networkSummary.degraded > 0 ? 'text-amber-400' : 'text-emerald-400')">
            {{ networkSummary.up || 0 }}/{{ networkSummary.total || 0 }}
          </span>
        </button>
      </div>
    </div>

    <!-- KARTU 2: THREAT & ANOMALY MATRIX (1fr - Memanjang & Fleksibel) -->
    <div id="kpi-card-prob" class="noc-panel p-3.5 px-4 rounded-lg flex flex-col justify-between">

      <div class="flex items-center justify-between mb-2">
        <div class="text-xs font-semibold uppercase tracking-wide text-noc-muted flex items-center gap-2 whitespace-nowrap">
          <span class="w-2 h-2 rounded-full shrink-0" :class="incidentDotClass"></span>
          <span>{{ t('dash_kpi_active_incidents').toUpperCase() }}</span>
        </div>
        <div class="text-xs text-noc-muted whitespace-nowrap">
          {{ t('dash_kpi_total') }}: <strong class="text-noc-text font-mono font-bold text-sm">{{ activeTotal }}</strong>
        </div>
      </div>

      <div class="grid grid-cols-3 sm:grid-cols-5 gap-1.5 sm:gap-2 text-center my-auto">
        <button
          v-for="tile in severityTiles"
          :key="tile.key"
          type="button"
          @click="$emit('open-sev', tile.key)"
          class="py-1.5 px-1.5 rounded-md border transition cursor-pointer hover:brightness-110"
          :class="tile.count > 0 ? tile.activeClass : 'bg-noc-void border-noc-border text-noc-muted'"
        >
          <span class="text-base font-extrabold font-mono tabular-nums leading-tight block">{{ tile.count }}</span>
          <span class="text-[10px] uppercase font-semibold block mt-0.5 tracking-normal truncate">{{ t(tile.labelKey) }}</span>
        </button>
      </div>
    </div>

    <!-- KARTU 3: SATELLITE CHRONO & PRECISION CLOCK -->
    <div
      id="dashClockWidget"
      class="noc-panel p-3.5 px-4 rounded-lg flex flex-col justify-between cursor-help"
      :title="`${currentTime} (UTC: ${currentUtcTime})`"
    >

      <div class="flex items-center justify-between mb-1">
        <div class="text-xs font-semibold uppercase tracking-wide text-noc-muted flex items-center gap-2 whitespace-nowrap">
          <span>{{ t('dash_kpi_system_clock').toUpperCase() }}</span>
        </div>
        <span class="text-[10px] px-1.5 py-0.5 rounded font-mono font-semibold border shrink-0" style="background-color: var(--status-ok-bg); color: var(--status-ok-text); border-color: var(--status-ok-border);">
          {{ t('dash_kpi_wita') }}
        </span>
      </div>

      <div class="flex items-center justify-between gap-3 my-auto">
        <div class="flex flex-col">
          <span class="text-sm font-semibold text-noc-text leading-tight">{{ clockDayStr }}</span>
          <span class="text-xs text-noc-muted leading-tight mt-0.5 font-mono tabular-nums">{{ clockDateStr }}</span>
        </div>
        <div class="w-[1px] h-9 bg-noc-border" aria-hidden="true"></div>
        <div class="flex items-baseline text-2xl font-bold text-noc-text tracking-wider font-mono tabular-nums">
          <span>{{ clockHours }}</span>
          <span class="text-noc-muted mx-0.5">:</span>
          <span>{{ clockMinutes }}</span>
          <span class="text-noc-muted mx-0.5">:</span>
          <span class="text-base font-semibold text-noc-accent">{{ clockSeconds }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../../i18n'
import { useControlPlaneStore } from '../../stores/controlPlane'

const props = defineProps({
  totalServers: { type: Number, default: 0 },
  upCount: { type: Number, default: 0 },
  downCount: { type: Number, default: 0 },
  activeTotal: { type: Number, default: 0 },
  dangerCount: { type: Number, default: 0 },
  criticalCount: { type: Number, default: 0 },
  warnCount: { type: Number, default: 0 },
  infoCount: { type: Number, default: 0 },
  ignoredCount: { type: Number, default: 0 },
  incidentDotClass: { type: String, default: '' },
  endpointSummary: { type: Object, default: () => ({ total: 0, up: 0, down: 0, degraded: 0 }) },
  networkSummary: { type: Object, default: () => ({ total: 0, up: 0, down: 0, degraded: 0 }) },
})

const emit = defineEmits(['nav', 'open-sev'])

const { t, locale } = useI18n()
const store = useControlPlaneStore()

function navToCategory(category) {
  store.requestedAssetCategory = category
  emit('nav', 'assets')
}

const severityTiles = computed(() => [
  { key: 'danger', count: props.dangerCount, labelKey: 'sev_danger', activeClass: 'bg-rose-950/90 border-rose-500 text-rose-300 font-bold' },
  { key: 'critical', count: props.criticalCount, labelKey: 'sev_critical', activeClass: 'bg-orange-950/90 border-orange-500 text-orange-300 font-bold' },
  { key: 'warning', count: props.warnCount, labelKey: 'sev_warning', activeClass: 'bg-amber-950/90 border-amber-500 text-amber-300 font-bold' },
  { key: 'info', count: props.infoCount, labelKey: 'sev_info', activeClass: 'bg-cyan-950/90 border-cyan-500 text-cyan-300 font-bold' },
  { key: 'ignored', count: props.ignoredCount, labelKey: 'sev_ignored', activeClass: 'bg-slate-900/90 border-slate-500 text-slate-300 font-bold' }
])

const clockDayStr = ref('')
const clockDateStr = ref('')
const clockHours = ref('00')
const clockMinutes = ref('00')
const clockSeconds = ref('00')
const currentTime = ref('')
const currentUtcTime = ref('')
let clockTimer = null

function updateClock() {
  const now = new Date()
  const isId = locale.value === 'id'
  const witaFormatter = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Makassar',
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23'
  })
  const pMap = {}
  for (const p of witaFormatter.formatToParts(now)) pMap[p.type] = p.value
  const dayFormatter = new Intl.DateTimeFormat(isId ? 'id-ID' : 'en-US', { timeZone: 'Asia/Makassar', weekday: 'long' })
  const monthFormatter = new Intl.DateTimeFormat(isId ? 'id-ID' : 'en-US', { timeZone: 'Asia/Makassar', month: 'long' })
  clockDayStr.value = dayFormatter.format(now)
  clockDateStr.value = `${pMap.day} ${monthFormatter.format(now)} ${pMap.year}`
  clockHours.value = pMap.hour || '00'
  clockMinutes.value = pMap.minute || '00'
  clockSeconds.value = pMap.second || '00'
  currentTime.value = `${clockHours.value}:${clockMinutes.value}:${clockSeconds.value} WITA`
  currentUtcTime.value = now.toUTCString()
}

onMounted(() => {
  updateClock()
  clockTimer = setInterval(updateClock, 1000)
})

onUnmounted(() => {
  if (clockTimer) clearInterval(clockTimer)
})
</script>
