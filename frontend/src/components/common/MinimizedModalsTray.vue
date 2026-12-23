<script setup lang="ts">
import { minimizedModals } from '../../utils/useModalMinimize'
</script>

<template>
  <div
    v-for="item in minimizedModals"
    :key="item.id"
    class="pointer-events-auto bg-noc-card border border-cyan-500/50 rounded-xl shadow-lg p-2 px-3 flex items-center gap-2.5 transition-all hover:border-cyan-400 select-none font-mono"
  >
    <button
      type="button"
      @click="item.restore()"
      class="flex items-center gap-2 text-left cursor-pointer min-w-0"
      :title="`Restore: ${item.title}${item.subtitle ? ` (${item.subtitle})` : ''}`"
      :aria-label="`Restore ${item.title}`"
    >
      <svg class="w-3.5 h-3.5 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <rect width="18" height="18" x="3" y="3" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/>
      </svg>
      <div class="min-w-0">
        <div class="text-xs font-bold text-gray-100 truncate max-w-[260px]">{{ item.title }}</div>
        <div v-if="item.subtitle" class="text-[11px] text-cyan-300/90 truncate max-w-[260px]">{{ item.subtitle }}</div>
      </div>
    </button>

    <div class="flex items-center gap-1 border-l border-gray-700/80 pl-2">
      <button
        type="button"
        @click="item.restore()"
        class="w-7 h-7 flex items-center justify-center rounded bg-cyan-950/80 border border-cyan-600/50 text-cyan-300 hover:bg-cyan-800 hover:text-white transition cursor-pointer"
        title="Restore"
        aria-label="Restore"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/>
          <line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/>
        </svg>
      </button>
      <button
        type="button"
        @click="item.close()"
        class="w-7 h-7 flex items-center justify-center rounded text-gray-400 hover:text-rose-400 hover:bg-rose-950/40 transition cursor-pointer"
        title="Close"
        aria-label="Close"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
          <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
        </svg>
      </button>
    </div>
  </div>
</template>
