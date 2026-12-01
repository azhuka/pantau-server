<template>
  <div class="dash-kpi-grid">
    <!-- KARTU 1: ASSET STATUS (Kompak 220px - 250px) -->
    <a
      href="#assets"
      @click.prevent="$emit('nav', 'assets')"
      id="kpi-card-total"
      class="hud-tactical-card p-3.5 px-4 rounded-xl flex flex-col justify-between hover:border-cyan-400/50 transition cursor-pointer group shadow-lg"
      :title="t('dash_open_assets')"
    >
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>

      <div class="flex items-center justify-between mb-1.5">
        <div class="text-xs font-bold uppercase tracking-wider text-gray-400 font-mono flex items-center gap-2 whitespace-nowrap">
          <svg class="w-3.5 h-3.5 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
            <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
            <line x1="6" y1="6" x2="6.01" y2="6"/>
            <line x1="6" y1="18" x2="6.01" y2="18"/>
          </svg>
          <span>{{ t('dash_kpi_total_servers').toUpperCase() }}</span>
        </div>
        <svg class="w-3.5 h-3.5 text-gray-500 group-hover:text-cyan-400 transition shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>
        </svg>
      </div>

      <div class="flex items-center justify-between gap-2 flex-wrap">
        <div class="flex items-baseline gap-1.5 font-mono shrink-0">
          <span class="text-2xl font-black text-gray-100 leading-none tracking-tight">{{ totalServers }}</span>
          <span class="text-[11px] text-cyan-400 font-bold uppercase tracking-wider">{{ t('dash_kpi_host') }}</span>
        </div>
        <div class="flex items-center gap-1.5 font-mono text-xs shrink-0 whitespace-nowrap">
          <span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded font-bold whitespace-nowrap shrink-0 bg-emerald-950/80 text-emerald-300 border border-emerald-700/60" :title="t('online')">
            <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 beacon-live shrink-0"></span>
            <span>{{ upCount }} {{ t('dash_kpi_up').toUpperCase() }}</span>
          </span>
          <span
            class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded font-bold whitespace-nowrap shrink-0"
            :class="downCount > 0 ? 'bg-rose-950/80 text-rose-300 border border-rose-700/70 radar-critical' : 'bg-gray-800/80 text-gray-400 border border-gray-700'"
            :title="t('offline')"
          >
            <span class="w-1.5 h-1.5 rounded-full shrink-0" :class="downCount > 0 ? 'bg-rose-400 radar-critical' : 'bg-gray-500'"></span>
            <span>{{ downCount }} {{ t('dash_kpi_down').toUpperCase() }}</span>
          </span>
        </div>
      </div>
    </a>

    <!-- KARTU 2: THREAT & ANOMALY MATRIX (1fr - Memanjang & Fleksibel) -->
    <div id="kpi-card-prob" class="hud-tactical-card p-3.5 px-4 rounded-xl flex flex-col justify-between shadow-lg">
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>

      <div class="flex items-center justify-between mb-2">
        <div class="text-xs font-bold uppercase tracking-wider text-gray-400 font-mono flex items-center gap-2 whitespace-nowrap">
          <span class="w-2 h-2 rounded-full shrink-0" :class="incidentDotClass"></span>
          <span>{{ t('dash_kpi_active_incidents').toUpperCase() }}</span>
        </div>
        <div class="text-xs text-gray-400 font-mono whitespace-nowrap">
          {{ t('dash_kpi_total') }}: <strong class="text-cyan-300 font-bold text-sm">{{ activeTotal }}</strong>
        </div>
      </div>

      <div class="grid grid-cols-5 gap-2 text-center font-mono">
        <div
          v-for="tile in severityTiles"
          :key="tile.key"
          @click="$emit('open-sev', tile.key)"
          class="py-1.5 px-1.5 rounded border transition cursor-pointer hover:brightness-125 active:scale-95"
          :class="tile.count > 0 ? tile.activeClass : 'bg-gray-900/40 border-gray-800/80 text-gray-500'"
          :title="t(tile.labelKey)"
        >
          <span class="text-base font-extrabold leading-tight block">{{ tile.count }}</span>
          <span class="text-[9.5px] uppercase font-bold block mt-0.5 tracking-normal">{{ t(tile.labelKey) }}</span>
        </div>
      </div>
    </div>

    <!-- KARTU 3: SATELLITE CHRONO & PRECISION CLOCK -->
    <div
      id="dashClockWidget"
      class="hud-tactical-card p-3.5 px-4 rounded-xl flex flex-col justify-between shadow-lg cursor-help"
      :title="`${currentTime} (UTC: ${currentUtcTime})`"
    >
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>

      <div class="flex items-center justify-between mb-1">
        <div class="text-xs font-bold uppercase tracking-wider text-gray-400 font-mono flex items-center gap-2 whitespace-nowrap">
          <span class="w-2 h-2 rounded-full bg-emerald-400 beacon-live shrink-0"></span>
          <span>{{ t('dash_kpi_system_clock').toUpperCase() }}</span>
        </div>
        <span class="text-[10px] px-1.5 py-0.2 rounded bg-emerald-950/80 text-emerald-300 font-mono font-bold border border-emerald-700/60 shrink-0">
          {{ t('dash_kpi_wita') }}
        </span>
      </div>

      <div class="flex items-center justify-between gap-3">
        <div class="flex flex-col font-mono">
          <span class="text-sm font-bold text-gray-100 leading-tight">{{ clockDayStr }}</span>
          <span class="text-xs text-gray-400 leading-tight mt-0.5">{{ clockDateStr }}</span>
        </div>
        <div class="w-[1px] h-9 bg-cyan-500/20" aria-hidden="true"></div>
        <div class="flex items-baseline text-2xl font-black text-cyan-400 tracking-wider font-mono">
          <span>{{ clockHours }}</span>
          <span class="text-cyan-500/60 animate-pulse mx-0.5">:</span>
          <span>{{ clockMinutes }}</span>
          <span class="text-cyan-500/60 animate-pulse mx-0.5">:</span>
          <span class="text-cyan-300 text-base font-bold">{{ clockSeconds }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../../i18n'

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
  incidentDotClass: { type: String, default: '' }
})

defineEmits(['nav', 'open-sev'])

const { t, locale } = useI18n()

const severityTiles = computed(() => [
  { key: 'danger', count: props.dangerCount, labelKey: 'sev_danger', activeClass: 'bg-rose-950/90 border-rose-500 text-rose-300 font-bold shadow-[0_0_8px_rgba(244,63,94,0.3)]' },
  { key: 'critical', count: props.criticalCount, labelKey: 'sev_critical', activeClass: 'bg-orange-950/90 border-orange-500 text-orange-300 font-bold shadow-[0_0_8px_rgba(249,115,22,0.3)]' },
  { key: 'warning', count: props.warnCount, labelKey: 'sev_warning', activeClass: 'bg-amber-950/90 border-amber-500 text-amber-300 font-bold shadow-[0_0_8px_rgba(245,158,11,0.3)]' },
  { key: 'info', count: props.infoCount, labelKey: 'sev_info', activeClass: 'bg-cyan-950/90 border-cyan-500 text-cyan-300 font-bold shadow-[0_0_8px_rgba(56,189,248,0.3)]' },
  { key: 'ignored', count: props.ignoredCount, labelKey: 'sev_ignored', activeClass: 'bg-slate-900/90 border-slate-500 text-slate-300 font-bold shadow-[0_0_8px_rgba(148,163,184,0.3)]' }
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
    hour12: false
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
