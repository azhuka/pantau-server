<script setup>
defineProps({
  server: { type: Object, default: () => ({}) },
  isFullWindow: { type: Boolean, default: false },
  leaseSeconds: { type: Number, default: 0 },
})

const emit = defineEmits([
  'copy-ip',
  'lock',
  'minimize',
  'toggle-full-window',
  'close',
])

function formatLeaseTime(secs) {
  const s = Math.max(0, secs || 0)
  return String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0')
}
</script>

<template>
  <!-- FM Header -->
  <div class="bg-noc-surface border-b border-cyan-500/30 px-4 py-2 flex items-center justify-between select-none">
    <div class="flex items-center gap-2.5 min-w-0">
      <svg class="w-4 h-4 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/>
      </svg>
      <span class="text-xs font-bold text-cyan-300 uppercase tracking-wider shrink-0">
        REMOTE FILE MANAGER · {{ server?.hostname || 'Host' }}
      </span>
      <span
        v-if="server?.ip_address"
        class="text-[11px] px-1.5 py-0.5 rounded bg-cyan-950/80 border border-cyan-800 text-cyan-200 cursor-pointer hover:border-cyan-400 hidden sm:inline"
        @click="emit('copy-ip', server.ip_address)"
        title="Click to copy IP"
      >
        {{ server.ip_address }}
      </span>
    </div>

    <!-- Window Controls (aligned with Web Terminal titlebar) -->
    <div class="flex items-center gap-1.5 text-xs">
      <!-- Lease Countdown Timer Badge -->
      <span
        v-if="leaseSeconds > 0"
        class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded font-mono text-[11px] shrink-0"
        style="color:#facc15; border:1px solid rgba(234,179,8,0.3); background:rgba(234,179,8,0.08)"
        title="Remaining File Manager authorization lease time"
      >
        <svg class="w-2.5 h-2.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="12" cy="12" r="10" />
          <polyline points="12 6 12 12 16 14" />
        </svg>
        <span>{{ formatLeaseTime(leaseSeconds) }}</span>
      </span>

      <!-- Lock Session -->
      <button
        type="button"
        @click="emit('lock')"
        class="w-7 h-7 flex items-center justify-center rounded text-rose-400 hover:text-rose-300 hover:bg-rose-950/50 transition cursor-pointer"
        title="Lock File Manager Session"
        aria-label="Lock"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
          <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
        </svg>
      </button>

      <!-- Minimize -->
      <button
        type="button"
        @click="emit('minimize')"
        class="w-7 h-7 flex items-center justify-center rounded text-gray-400 hover:text-cyan-300 hover:bg-gray-800/80 transition cursor-pointer"
        title="Minimize"
        aria-label="Minimize"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <line x1="5" y1="12" x2="19" y2="12"/>
        </svg>
      </button>

      <!-- Full Screen / Exit Full Screen -->
      <button
        type="button"
        @click="emit('toggle-full-window')"
        class="w-7 h-7 flex items-center justify-center rounded text-gray-400 hover:text-cyan-300 hover:bg-gray-800/80 transition cursor-pointer"
        :title="isFullWindow ? 'Exit Full Screen' : 'Full Screen'"
        :aria-label="isFullWindow ? 'Exit Full Screen' : 'Full Screen'"
      >
        <svg v-if="!isFullWindow" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
        </svg>
        <svg v-else class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M8 3v3a2 2 0 0 1-2 2H3m18 0h-3a2 2 0 0 1-2-2V3m0 18v-3a2 2 0 0 1 2-2h3M3 16h3a2 2 0 0 1 2 2v3" />
        </svg>
      </button>

      <!-- Close -->
      <button
        type="button"
        @click="emit('close')"
        class="w-7 h-7 flex items-center justify-center rounded text-gray-400 hover:text-rose-400 hover:bg-rose-950/60 transition cursor-pointer"
        title="Close"
        aria-label="Close"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <line x1="18" y1="6" x2="6" y2="18"/>
          <line x1="6" y1="6" x2="18" y2="18"/>
        </svg>
      </button>
    </div>
  </div>
</template>
