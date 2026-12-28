<template>
  <div v-if="(aptTaskRunning && !aptRunnerOpen) || (server && (server.apt_upgradable || 0) > 0 && !aptTaskRunning)" class="space-y-3">
    <div
      v-if="aptTaskRunning && !aptRunnerOpen"
      class="bg-cyan-950/70 border border-cyan-500/50 rounded-xl px-4 py-2.5 flex items-center justify-between gap-3 text-xs font-mono"
    >
      <div class="flex items-center gap-2 text-cyan-200 min-w-0">
        <svg class="w-3.5 h-3.5 text-cyan-400 animate-spin shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>
        </svg>
        <span class="truncate">{{ aptTaskLabel }} is running in the background...</span>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <span class="px-2 py-0.5 rounded bg-gray-900/90 border border-cyan-800/60 text-cyan-300 text-[11px] tabular-nums">{{ aptElapsedFormatted }}</span>
        <button type="button" @click="$emit('view-output')" class="px-2.5 py-1 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold text-[11px] cursor-pointer transition">View Output</button>
      </div>
    </div>

    <div
      v-if="server && (server.apt_upgradable || 0) > 0 && !aptTaskRunning"
      class="bg-amber-950/35 border border-amber-500/30 rounded-xl px-4 py-2.5 flex items-center justify-between gap-3 text-xs font-mono"
    >
      <div class="flex items-center gap-2 text-amber-200 min-w-0">
        <svg class="w-3.5 h-3.5 text-amber-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="m16.5 9.4-9-5.19M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>
        </svg>
        <span class="truncate">{{ server.apt_upgradable }} OS package(s) upgradable on {{ server.hostname }}</span>
      </div>
      <button v-if="activeSubTab !== 'packages'" type="button" @click="$emit('view-packages')" class="px-2.5 py-1 rounded bg-amber-900/60 hover:bg-amber-800/80 border border-amber-500/40 text-amber-200 font-bold text-[11px] cursor-pointer transition shrink-0">View Packages</button>
    </div>
  </div>
</template>

<script setup>
defineProps({
  server: { type: Object, default: null },
  aptTaskRunning: { type: Boolean, default: false },
  aptRunnerOpen: { type: Boolean, default: false },
  aptTaskLabel: { type: String, default: '' },
  aptElapsedFormatted: { type: String, default: '00:00' },
  activeSubTab: { type: String, default: '' }
})

defineEmits(['view-output', 'view-packages'])
</script>
