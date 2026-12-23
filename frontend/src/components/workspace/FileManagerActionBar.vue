<script setup>
import { useI18n } from '../../i18n'

const { t } = useI18n()

defineProps({
  currentPath: { type: String, default: '/' },
  clipboard: { type: Object, default: null },
  searchFilter: { type: String, default: '' },
  selectedCount: { type: Number, default: 0 },
  feedbackMsg: { type: Object, default: null },
})

const emit = defineEmits([
  'new-file',
  'new-dir',
  'open-upload',
  'open-storage-triage',
  'open-terminal',
  'paste-clipboard',
  'clear-clipboard',
  'update:searchFilter',
  'clear-selection',
  'open-batch-chmod',
  'confirm-bulk-delete',
  'dismiss-feedback',
])
</script>

<template>
  <!-- Action & Filter Bar -->
  <div class="bg-noc-void border-b border-cyan-500/20 px-3 py-1.5 flex items-center justify-between gap-3 text-xs flex-wrap">
    <div class="flex items-center gap-1.5">
      <!-- + New File -->
      <button
        type="button"
        @click="emit('new-file')"
        class="px-2.5 py-1 rounded bg-gray-900 hover:bg-cyan-950 text-cyan-300 border border-cyan-800 hover:border-cyan-500 transition flex items-center gap-1 cursor-pointer font-bold"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="12" y1="5" x2="12" y2="19"/>
          <line x1="5" y1="12" x2="19" y2="12"/>
        </svg>
        <span>{{ t('fm_new_file') || 'New File' }}</span>
      </button>
      <!-- + New Folder -->
      <button
        type="button"
        @click="emit('new-dir')"
        class="px-2.5 py-1 rounded bg-gray-900 hover:bg-cyan-950 text-cyan-300 border border-cyan-800 hover:border-cyan-500 transition flex items-center gap-1 cursor-pointer font-bold"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/>
          <line x1="12" y1="10" x2="12" y2="16"/>
          <line x1="9" y1="13" x2="15" y2="13"/>
        </svg>
        <span>{{ t('fm_new_dir') || 'New Folder' }}</span>
      </button>
      <!-- Upload File -->
      <button
        type="button"
        @click="emit('open-upload')"
        class="px-2.5 py-1 rounded bg-gray-900 hover:bg-cyan-950 text-cyan-300 border border-cyan-800 hover:border-cyan-500 transition flex items-center gap-1 cursor-pointer font-bold"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
          <polyline points="17 8 12 3 7 8"/>
          <line x1="12" y1="3" x2="12" y2="15"/>
        </svg>
        <span>{{ t('fm_upload_file') || 'Upload File' }}</span>
      </button>
      <!-- Analyze Storage -->
      <button
        type="button"
        @click="emit('open-storage-triage')"
        class="px-2.5 py-1 rounded bg-gray-900 hover:bg-cyan-950 text-amber-300 border border-amber-800/70 hover:border-amber-500 transition flex items-center gap-1 cursor-pointer font-bold"
        title="Analyze Storage &amp; Reclaim Space"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"/>
        </svg>
        <span>Analyze Storage</span>
      </button>
      <!-- Open Terminal Here -->
      <button
        type="button"
        @click="emit('open-terminal', currentPath)"
        class="px-2.5 py-1 rounded bg-gray-900 hover:bg-cyan-950 text-emerald-300 border border-emerald-800/70 hover:border-emerald-500 transition flex items-center gap-1 cursor-pointer font-bold"
        title="Open terminal here"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>
        </svg>
        <span>Terminal</span>
      </button>
      <!-- Paste (visible when clipboard has items) -->
      <button
        v-if="clipboard && clipboard.items && clipboard.items.length > 0"
        type="button"
        @click="emit('paste-clipboard')"
        class="px-2.5 py-1 rounded bg-cyan-900/80 hover:bg-cyan-800 text-cyan-200 border border-cyan-500 transition flex items-center gap-1 cursor-pointer font-bold"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>
          <rect x="8" y="2" width="8" height="4" rx="1" ry="1"/>
        </svg>
        <span>{{ t('fm_paste') || 'Paste' }} ({{ clipboard.items.length }})</span>
      </button>
    </div>

    <div class="flex items-center gap-2">
      <!-- Filter input -->
      <div class="relative flex items-center">
        <input
          :value="searchFilter"
          @input="emit('update:searchFilter', $event.target.value)"
          type="text"
          placeholder="Filter files..."
          class="w-48 bg-noc-void border border-cyan-900 focus:border-cyan-400 rounded px-2.5 py-1 text-xs text-gray-100 placeholder-gray-500 focus:outline-none transition"
        />
        <button
          v-if="searchFilter"
          @click="emit('update:searchFilter', '')"
          class="absolute right-2 text-gray-500 hover:text-gray-300 cursor-pointer"
          title="Clear"
         aria-label="Clear">
          <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
      <!-- Auto .bak Badge -->
      <span class="text-[10px] text-amber-400 font-bold px-2 py-0.5 rounded bg-amber-950/60 border border-amber-800/60 hidden sm:inline select-none">
        AUTO .bak ENABLED
      </span>
    </div>
  </div>

  <!-- Floating Clipboard Bar -->
  <div
    v-if="clipboard && clipboard.items && clipboard.items.length > 0"
    class="bg-cyan-950/60 border-b border-cyan-500/30 px-3 py-1.5 flex items-center justify-between text-xs transition"
  >
    <div class="flex items-center gap-2">
      <span class="font-bold text-cyan-300">
        {{ clipboard.items.length }} {{ t('fm_ready_to_paste') || 'item(s) ready to paste' }}
        <span class="text-cyan-400/70 font-mono text-[11px]">({{ clipboard.mode === 'cut' ? 'cut' : 'copied' }})</span>
      </span>
    </div>
    <div class="flex items-center gap-2">
      <button
        type="button"
        @click="emit('paste-clipboard')"
        class="px-2.5 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold cursor-pointer transition text-xs flex items-center gap-1"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>
          <rect x="8" y="2" width="8" height="4" rx="1" ry="1"/>
        </svg>
        <span>{{ t('fm_paste_here') || 'Paste Here' }}</span>
      </button>
      <button
        type="button"
        @click="emit('clear-clipboard')"
        class="px-2 py-1 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 cursor-pointer text-xs"
      >
        {{ t('fm_cancel') || 'Cancel' }}
      </button>
    </div>
  </div>

  <!-- Bulk Action Bar (when items are selected) -->
  <div
    v-if="selectedCount > 0"
    class="bg-cyan-950/40 border-b border-cyan-500/40 px-3 py-1.5 flex items-center justify-between text-xs transition"
  >
    <div class="flex items-center gap-2">
      <span class="font-bold text-cyan-300">{{ selectedCount }} items selected</span>
      <button
        @click="emit('clear-selection')"
        class="text-[11px] text-gray-400 hover:text-gray-200 underline cursor-pointer"
      >
        Clear (Esc)
      </button>
    </div>
    <div class="flex items-center gap-2">
      <button
        @click="emit('open-batch-chmod')"
        class="px-2.5 py-1 rounded bg-cyan-950 text-cyan-300 border border-cyan-800 hover:bg-cyan-900 cursor-pointer font-bold text-xs transition"
      >
        Batch Chmod
      </button>
      <button
        @click="emit('confirm-bulk-delete')"
        class="px-2.5 py-1 rounded bg-rose-950 text-rose-300 border border-rose-800 hover:bg-rose-900 cursor-pointer font-bold text-xs transition"
      >
        Delete Selected
      </button>
    </div>
  </div>

  <!-- Feedback Notification Toast -->
  <div
    v-if="feedbackMsg"
    class="mx-3 mt-2 px-3 py-1.5 rounded text-xs flex items-center justify-between border"
    :class="feedbackMsg.type === 'error' ? 'bg-rose-950/80 border-rose-800 text-rose-300' : 'bg-emerald-950/80 border-emerald-800 text-emerald-300'"
  >
    <span>{{ feedbackMsg.text }}</span>
    <button @click="emit('dismiss-feedback')" class="ml-2 cursor-pointer" title="Dismiss" aria-label="Dismiss"><svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
  </div>
</template>
