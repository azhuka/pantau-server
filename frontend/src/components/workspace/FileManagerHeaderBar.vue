<script setup>
defineProps({
  server: { type: Object, default: () => ({}) },
  isFullWindow: { type: Boolean, default: false },
  isFullscreen: { type: Boolean, default: false },
})

const emit = defineEmits([
  'copy-ip',
  'lock',
  'toggle-full-window',
  'toggle-fullscreen',
  'popout',
  'close',
])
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

    <!-- Window Controls -->
    <div class="flex items-center gap-1 text-xs">
      <!-- Lock Session -->
      <button
        type="button"
        @click="emit('lock')"
        class="px-2 h-7 flex items-center justify-center gap-1 rounded text-amber-300 hover:text-white bg-amber-950/50 hover:bg-amber-900 border border-amber-700/60 transition cursor-pointer font-bold mr-1"
        title="Lock File Manager Session"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
          <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
        </svg>
        <span class="hidden sm:inline">Lock</span>
      </button>
      <!-- Full Window -->
      <button
        @click="emit('toggle-full-window')"
        class="w-7 h-7 flex items-center justify-center rounded text-gray-400 hover:text-cyan-300 hover:bg-gray-800/80 transition cursor-pointer"
        :title="isFullWindow ? 'Restore window' : 'Full Window'"
      >
        <svg v-if="!isFullWindow" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect width="18" height="18" x="3" y="3" rx="2"/>
          <line x1="3" y1="9" x2="21" y2="9"/>
        </svg>
        <svg v-else class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect width="13" height="13" x="8" y="3" rx="1.5"/>
          <path d="M4 8H3a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1h11a1 1 0 0 0 1-1v-1"/>
        </svg>
      </button>
      <!-- Fullscreen -->
      <button
        @click="emit('toggle-fullscreen')"
        class="w-7 h-7 flex items-center justify-center rounded text-gray-400 hover:text-cyan-300 hover:bg-gray-800/80 transition cursor-pointer"
        :title="isFullscreen ? 'Exit Fullscreen' : 'Fullscreen'"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="15 3 21 3 21 9"/>
          <polyline points="9 21 3 21 3 15"/>
          <line x1="21" y1="3" x2="14" y2="10"/>
          <line x1="3" y1="21" x2="10" y2="14"/>
        </svg>
      </button>
      <!-- Popout -->
      <button
        @click="emit('popout')"
        class="w-7 h-7 flex items-center justify-center rounded text-cyan-400 hover:text-white bg-cyan-950/60 hover:bg-cyan-900 border border-cyan-800/50 hover:border-cyan-500 transition cursor-pointer"
        title="Pop-out Window"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
          <polyline points="15 3 21 3 21 9"/>
          <line x1="10" y1="14" x2="21" y2="3"/>
        </svg>
      </button>
      <!-- Close -->
      <button
        @click="emit('close')"
        class="w-7 h-7 flex items-center justify-center rounded text-gray-400 hover:text-rose-400 hover:bg-rose-950/60 transition cursor-pointer"
        title="Close (Esc)"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <line x1="18" y1="6" x2="6" y2="18"/>
          <line x1="6" y1="6" x2="18" y2="18"/>
        </svg>
      </button>
    </div>
  </div>
</template>
