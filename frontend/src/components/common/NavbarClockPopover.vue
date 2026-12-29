<template>
  <button
    ref="triggerRef"
    type="button"
    @click="togglePopover"
    class="h-[28px] px-2 rounded border border-noc-border bg-noc-void text-noc-text hover:border-noc-border-strong transition cursor-pointer inline-flex items-center gap-1.5 shrink-0 font-mono tabular-nums text-[12px]"
    :class="{ 'noc-accent-active': isOpen }"
    :title="`${clockHours}:${clockMinutes}:${clockSeconds} WITA — Click for date & calendar`"
    aria-label="System Clock and Calendar"
    :aria-expanded="isOpen"
  >
    <Clock :size="13" :stroke-width="2" class="text-noc-accent shrink-0" />
    <span class="font-semibold tracking-tight">{{ clockHours }}:{{ clockMinutes }}<span class="text-noc-muted">:</span><span class="text-noc-accent">{{ clockSeconds }}</span></span>
  </button>

  <Teleport to="body">
    <div
      v-if="isOpen"
      ref="panelRef"
      role="dialog"
      aria-modal="false"
      aria-label="System Clock & Calendar"
      :style="popoverStyle"
      class="fixed z-[65] w-[288px] bg-noc-surface border border-noc-border-strong rounded-lg shadow-2xl overflow-hidden flex flex-col select-none"
    >
      <!-- Header: Live Time Details -->
      <div class="px-3.5 py-2.5 border-b border-noc-border bg-noc-elevated/90">
        <div class="flex items-start justify-between gap-2">
          <div>
            <div class="flex items-baseline gap-1.5 font-mono tabular-nums">
              <span class="text-xl font-bold text-noc-text tracking-wider">{{ clockHours }}:{{ clockMinutes }}</span>
              <span class="text-sm font-semibold text-noc-accent">:{{ clockSeconds }}</span>
              <span class="ml-1 text-[10px] px-1.5 py-0.5 rounded font-semibold border bg-[var(--status-ok-bg)] text-[var(--status-ok-text)] border-[var(--status-ok-border)]">WITA</span>
            </div>
            <div class="text-xs font-semibold text-noc-text mt-0.5">{{ clockDayStr }}, {{ clockDateStr }}</div>
            <div class="text-[11px] font-mono text-noc-muted mt-0.5">UTC: {{ currentUtcShort }}</div>
          </div>
          <button
            type="button"
            @click="isOpen = false"
            class="w-6 h-6 inline-flex items-center justify-center rounded border border-noc-border bg-noc-void text-noc-muted hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer shrink-0"
            title="Close"
            aria-label="Close"
          >
            <X :size="12" :stroke-width="2.2" />
          </button>
        </div>
      </div>

      <!-- Calendar Section -->
      <div class="p-3">
        <div class="flex items-center justify-between mb-2">
          <button
            type="button"
            @click="shiftMonth(-1)"
            class="w-6 h-6 inline-flex items-center justify-center rounded border border-noc-border bg-noc-void text-noc-sub hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer"
            title="Previous month"
            aria-label="Previous month"
          >
            <ChevronLeft :size="13" :stroke-width="2" />
          </button>
          <div class="flex items-center gap-1.5">
            <span class="text-xs font-bold text-noc-text">{{ viewMonthLabel }}</span>
            <button
              v-if="!isViewingCurrentMonth"
              type="button"
              @click="resetToToday"
              class="px-1.5 py-0.5 text-[10px] font-semibold rounded border border-noc-border bg-noc-void text-noc-accent hover:border-noc-border-strong transition cursor-pointer"
              title="Jump to current month"
            >
              Today
            </button>
          </div>
          <button
            type="button"
            @click="shiftMonth(1)"
            class="w-6 h-6 inline-flex items-center justify-center rounded border border-noc-border bg-noc-void text-noc-sub hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer"
            title="Next month"
            aria-label="Next month"
          >
            <ChevronRight :size="13" :stroke-width="2" />
          </button>
        </div>

        <div class="grid grid-cols-7 gap-0.5 text-center text-[10px] font-semibold text-noc-muted mb-1">
          <span v-for="d in weekdays" :key="d" class="py-1">{{ d }}</span>
        </div>

        <div class="grid grid-cols-7 gap-0.5 text-center font-mono text-[11px] tabular-nums">
          <span
            v-for="cell in calendarCells"
            :key="cell.key"
            class="h-7 inline-flex items-center justify-center rounded transition"
            :class="[
              cell.isToday
                ? 'bg-noc-accent text-white font-bold ring-1 ring-noc-accent/60'
                : cell.inMonth
                  ? 'text-noc-text hover:bg-noc-card-hover'
                  : 'text-noc-muted/40'
            ]"
          >
            {{ cell.day }}
          </span>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { Clock, X, ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { useI18n } from '../../i18n'
import { useModalEsc } from '../../utils/useModalEsc'

const { locale } = useI18n()

const isOpen = ref(false)
const triggerRef = ref(null)
const panelRef = ref(null)
const popoverStyle = ref({ top: '52px', right: '16px' })

const clockDayStr = ref('')
const clockDateStr = ref('')
const clockHours = ref('00')
const clockMinutes = ref('00')
const clockSeconds = ref('00')
const currentUtcShort = ref('')

const todayYear = ref(2026)
const todayMonth = ref(0)
const todayDay = ref(1)
const viewYear = ref(2026)
const viewMonth = ref(0)

const weekdays = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa']

function updateClock() {
  const now = new Date()
  const isId = locale.value === 'id'
  const witaFmt = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Makassar',
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
  })
  const pMap = {}
  for (const p of witaFmt.formatToParts(now)) pMap[p.type] = p.value

  const dayFmt = new Intl.DateTimeFormat(isId ? 'id-ID' : 'en-US', { timeZone: 'Asia/Makassar', weekday: 'long' })
  const monthFmt = new Intl.DateTimeFormat(isId ? 'id-ID' : 'en-US', { timeZone: 'Asia/Makassar', month: 'long' })

  clockDayStr.value = dayFmt.format(now)
  clockDateStr.value = `${pMap.day} ${monthFmt.format(now)} ${pMap.year}`
  clockHours.value = pMap.hour || '00'
  clockMinutes.value = pMap.minute || '00'
  clockSeconds.value = pMap.second || '00'

  const utcH = String(now.getUTCHours()).padStart(2, '0')
  const utcM = String(now.getUTCMinutes()).padStart(2, '0')
  const utcS = String(now.getUTCSeconds()).padStart(2, '0')
  currentUtcShort.value = `${utcH}:${utcM}:${utcS}`

  todayYear.value = Number(pMap.year)
  todayMonth.value = Number(pMap.month) - 1
  todayDay.value = Number(pMap.day)
}

function updatePosition() {
  const rect = triggerRef.value?.getBoundingClientRect()
  if (!rect) return
  const width = 288
  const left = Math.max(12, Math.min(window.innerWidth - width - 12, rect.right - width))
  popoverStyle.value = {
    top: `${Math.round(rect.bottom + 8)}px`,
    left: `${Math.round(left)}px`,
  }
}

function togglePopover() {
  if (!isOpen.value) {
    viewYear.value = todayYear.value
    viewMonth.value = todayMonth.value
    updatePosition()
    isOpen.value = true
  } else {
    isOpen.value = false
  }
}

function shiftMonth(delta) {
  let m = viewMonth.value + delta
  let y = viewYear.value
  if (m < 0) { m = 11; y -= 1 }
  if (m > 11) { m = 0; y += 1 }
  viewMonth.value = m
  viewYear.value = y
}

function resetToToday() {
  viewYear.value = todayYear.value
  viewMonth.value = todayMonth.value
}

const isViewingCurrentMonth = computed(() =>
  viewYear.value === todayYear.value && viewMonth.value === todayMonth.value
)

const viewMonthLabel = computed(() => {
  const dt = new Date(Date.UTC(viewYear.value, viewMonth.value, 1))
  return new Intl.DateTimeFormat(locale.value === 'id' ? 'id-ID' : 'en-US', {
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(dt)
})

const calendarCells = computed(() => {
  const y = viewYear.value
  const m = viewMonth.value
  const firstDow = new Date(Date.UTC(y, m, 1)).getUTCDay()
  const daysInMonth = new Date(Date.UTC(y, m + 1, 0)).getUTCDate()
  const prevMonthDays = new Date(Date.UTC(y, m, 0)).getUTCDate()

  const cells = []
  for (let i = firstDow - 1; i >= 0; i--) {
    cells.push({ key: `p-${i}`, day: prevMonthDays - i, inMonth: false, isToday: false })
  }
  for (let d = 1; d <= daysInMonth; d++) {
    const isToday = y === todayYear.value && m === todayMonth.value && d === todayDay.value
    cells.push({ key: `c-${d}`, day: d, inMonth: true, isToday })
  }
  const rem = (7 - (cells.length % 7)) % 7
  for (let n = 1; n <= rem; n++) {
    cells.push({ key: `n-${n}`, day: n, inMonth: false, isToday: false })
  }
  return cells
})

function onDocMouseDown(e) {
  if (!isOpen.value) return
  if (panelRef.value?.contains(e.target) || triggerRef.value?.contains(e.target)) return
  isOpen.value = false
}

useModalEsc(() => isOpen.value, () => { isOpen.value = false })

let clockTimer = null
onMounted(() => {
  updateClock()
  viewYear.value = todayYear.value
  viewMonth.value = todayMonth.value
  clockTimer = setInterval(updateClock, 1000)
  document.addEventListener('mousedown', onDocMouseDown)
  window.addEventListener('resize', updatePosition)
})

onUnmounted(() => {
  if (clockTimer) clearInterval(clockTimer)
  document.removeEventListener('mousedown', onDocMouseDown)
  window.removeEventListener('resize', updatePosition)
})
</script>
