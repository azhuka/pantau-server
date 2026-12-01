<script setup>
defineProps({
  editingFile: { type: Object, default: null },
  modelValue: { type: String, default: '' },
  editorLineCount: { type: Number, default: 0 },
  savingFile: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'save', 'close'])
</script>

<template>
  <div
    v-if="editingFile"
    class="absolute inset-0 bg-[#060a15] z-40 flex flex-col p-4 space-y-2 select-text"
    @keydown.ctrl.s.prevent="emit('save')"
    @keydown.meta.s.prevent="emit('save')"
  >
    <!-- Editor Header -->
    <div class="flex items-center justify-between border-b border-cyan-500/30 pb-2 select-none">
      <div class="flex items-center gap-2 min-w-0">
        <svg class="w-4 h-4 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>
        </svg>
        <span class="text-xs font-bold text-cyan-300 font-mono truncate">
          Editor: {{ editingFile.name }}
        </span>
        <span class="text-[10px] text-emerald-400 font-mono bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-800 hidden sm:inline shrink-0">
          auto .bak backup
        </span>
        <span class="text-[10px] text-gray-400 font-mono hidden md:inline shrink-0">
          Lines: {{ editorLineCount }} · Chars: {{ modelValue.length }}
        </span>
      </div>

      <!-- Editor Actions -->
      <div class="flex items-center gap-2 shrink-0">
        <button
          type="button"
          @click="emit('save')"
          class="px-3 py-1 bg-emerald-600 hover:bg-emerald-500 text-white font-bold rounded text-xs cursor-pointer flex items-center gap-1.5 transition"
          :disabled="savingFile"
          :title="savingFile ? 'Saving file...' : 'Save file (Ctrl+S)'"
        >
          <svg v-if="!savingFile" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/>
            <polyline points="17 21 17 13 7 13 7 21"/>
            <polyline points="7 3 7 8 15 8"/>
          </svg>
          <span>{{ savingFile ? 'Saving...' : 'Save (Ctrl+S)' }}</span>
        </button>
        <button
          type="button"
          @click="emit('close')"
          class="px-3 py-1 bg-gray-800 hover:bg-gray-700 text-gray-200 rounded text-xs cursor-pointer transition"
        >
          Close
        </button>
      </div>
    </div>

    <!-- Editor Textarea -->
    <textarea
      :value="modelValue"
      @input="emit('update:modelValue', $event.target.value)"
      class="flex-1 w-full bg-[#03050a] border border-cyan-900/80 rounded p-3 text-xs font-mono text-gray-100 focus:outline-none focus:border-cyan-400 resize-none leading-relaxed tab-4"
      spellcheck="false"
      placeholder="File content..."
    ></textarea>
  </div>
</template>
