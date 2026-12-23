<script setup>
import { ref, watch, nextTick } from 'vue'
import { useI18n } from '../../i18n'

const { t } = useI18n()

const props = defineProps({
  historyIndex: { type: Number, default: -1 },
  historyStackLength: { type: Number, default: 0 },
  currentPath: { type: String, default: '/' },
  loading: { type: Boolean, default: false },
  isManualPathInput: { type: Boolean, default: false },
  manualPathInputValue: { type: String, default: '' },
  breadcrumbSegments: { type: Array, default: () => [] },
  bookmarks: { type: Array, default: () => [] },
})

const emit = defineEmits([
  'go-back',
  'go-forward',
  'navigate-up',
  'load-directory',
  'refresh',
  'update:isManualPathInput',
  'update:manualPathInputValue',
  'submit-manual-path',
  'toggle-manual-path',
  'open-terminal-at-path',
])

const manualPathInputRef = ref(null)
watch(() => props.isManualPathInput, (val) => {
  if (val) nextTick(() => manualPathInputRef.value?.focus())
})
</script>

<template>
  <!-- Navigation & Address Bar (Dual Mode) -->
  <div class="bg-noc-void border-b border-cyan-500/20 px-3 py-1.5 flex items-center gap-2 flex-wrap">
    <!-- Navigation Buttons -->
    <div class="flex items-center gap-1 shrink-0">
      <button
        type="button"
        class="w-7 h-7 rounded border border-gray-700 bg-gray-900/80 hover:bg-gray-800 text-gray-300 disabled:opacity-30 disabled:cursor-not-allowed flex items-center justify-center cursor-pointer transition"
        :disabled="historyIndex <= 0"
        @click="emit('go-back')"
        title="Back"
       aria-label="Back">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="15 18 9 12 15 6"/>
        </svg>
      </button>
      <button
        type="button"
        class="w-7 h-7 rounded border border-gray-700 bg-gray-900/80 hover:bg-gray-800 text-gray-300 disabled:opacity-30 disabled:cursor-not-allowed flex items-center justify-center cursor-pointer transition"
        :disabled="historyIndex >= historyStackLength - 1"
        @click="emit('go-forward')"
        title="Forward"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="9 18 15 12 9 6"/>
        </svg>
      </button>
      <button
        type="button"
        class="w-7 h-7 rounded border border-gray-700 bg-gray-900/80 hover:bg-gray-800 text-gray-300 disabled:opacity-30 disabled:cursor-not-allowed flex items-center justify-center cursor-pointer transition"
        :disabled="currentPath === '/' || !currentPath"
        @click="emit('navigate-up')"
        title="Up One Level"
       aria-label="Up One Level">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="18 15 12 9 6 15"/>
        </svg>
      </button>
      <button
        type="button"
        class="w-7 h-7 rounded border border-gray-700 bg-gray-900/80 hover:bg-gray-800 text-gray-300 flex items-center justify-center cursor-pointer transition"
        @click="emit('load-directory', '/home/operator')"
        title="Home (~)"
       aria-label="Home (~)">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>
          <polyline points="9 22 9 12 15 12 15 22"/>
        </svg>
      </button>
      <button
        type="button"
        class="w-7 h-7 rounded border border-gray-700 bg-gray-900/80 hover:bg-gray-800 text-gray-300 flex items-center justify-center cursor-pointer transition"
        @click="emit('refresh')"
        title="Refresh Directory"
       aria-label="Refresh Directory">
        <svg class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
          <path d="M3 3v5h5"/>
          <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/>
          <path d="M16 21h5v-5"/>
        </svg>
      </button>
    </div>

    <!-- Address Bar Container -->
    <div class="flex-1 min-w-[260px] bg-noc-void border border-cyan-900/80 focus-within:border-cyan-400 rounded px-2.5 py-1 flex items-center gap-1.5 transition text-xs">
      <!-- Mode 1: Interactive Breadcrumbs -->
      <div v-if="!isManualPathInput" class="flex items-center gap-1 overflow-x-auto whitespace-nowrap scrollbar-none flex-1 select-none">
        <span
          @click="emit('load-directory', '/')"
          class="px-1.5 py-0.5 rounded text-gray-400 hover:text-cyan-300 hover:bg-cyan-950/60 cursor-pointer font-bold"
          :class="{ '!text-cyan-300 font-extrabold': currentPath === '/' }"
        >
          /
        </span>
        <template v-for="(seg, idx) in breadcrumbSegments" :key="idx">
          <span class="text-cyan-800 text-[11px]">&gt;</span>
          <span
            @click="emit('load-directory', seg.path)"
            class="px-1.5 py-0.5 rounded cursor-pointer transition"
            :class="idx === breadcrumbSegments.length - 1 ? 'text-gray-100 font-bold bg-cyan-950/40' : 'text-gray-400 hover:text-cyan-300 hover:bg-cyan-950/40'"
          >
            {{ seg.name }}
          </span>
        </template>
      </div>

      <!-- Mode 2: Manual Path Input Form -->
      <form v-else class="flex items-center gap-1.5 flex-1" @submit.prevent="emit('submit-manual-path')">
        <span class="text-cyan-400 font-bold">&gt;</span>
        <input
          ref="manualPathInputRef"
          :value="manualPathInputValue"
          @input="emit('update:manualPathInputValue', $event.target.value)"
          type="text"
          class="flex-1 bg-transparent border-none text-gray-100 text-xs font-mono focus:outline-none"
          placeholder="/enter/path/here"
          @keydown.esc="emit('update:isManualPathInput', false)"
        />
        <button
          type="button"
          class="text-gray-400 hover:text-gray-200 px-1 cursor-pointer"
          @click="emit('update:isManualPathInput', false)"
          title="Cancel"
         aria-label="Cancel">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </form>

      <!-- Toggle Manual Input Button -->
      <button
        type="button"
        class="text-gray-400 hover:text-cyan-300 p-1 rounded hover:bg-gray-800 transition cursor-pointer shrink-0"
        @click="emit('toggle-manual-path')"
        title="Edit / Paste Path Manually"
       aria-label="Edit / Paste Path Manually">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>
        </svg>
      </button>

      <!-- Open Terminal at Path -->
      <button
        type="button"
        class="text-gray-400 hover:text-cyan-300 p-1 rounded hover:bg-gray-800 transition cursor-pointer shrink-0"
        @click="emit('open-terminal-at-path')"
        :title="t('fm_terminal_at_path') || 'Open Web Terminal at this path'"
       :aria-label="t('fm_terminal_at_path') || 'Open Web Terminal at this path'">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="4 17 10 11 4 5"/>
          <line x1="12" y1="19" x2="20" y2="19"/>
        </svg>
      </button>
    </div>
  </div>

  <!-- Dynamic Bookmarks Bar (Physically verified on host) -->
  <div v-if="bookmarks.length > 0" class="bg-noc-void border-b border-cyan-500/15 px-3 py-1 flex items-center gap-1.5 flex-wrap text-[11px] select-none">
    <span class="text-[10px] uppercase font-bold text-gray-400 flex items-center gap-1 tracking-wider mr-1">
      <svg class="w-3 h-3 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"/>
      </svg>
      {{ t('fm_bookmarks_label') || 'Bookmarks:' }}
    </span>
    <button
      v-for="bm in bookmarks"
      :key="bm.path"
      type="button"
      class="px-2 py-0.5 rounded border transition cursor-pointer"
      :class="currentPath === bm.path ? 'bg-cyan-950 text-cyan-300 border-cyan-600 font-bold' : 'bg-gray-900/60 text-gray-400 border-gray-800 hover:text-cyan-200 hover:border-cyan-800'"
      @click="emit('load-directory', bm.path)"
      :title="bm.title"
    >
      {{ bm.label }}
    </button>
  </div>
</template>
