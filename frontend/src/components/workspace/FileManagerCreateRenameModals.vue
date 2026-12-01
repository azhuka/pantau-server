<script setup>
import { useI18n } from '../../i18n'

const { t } = useI18n()

defineProps({
  currentPath: { type: String, default: '/' },
  showNewFileDialog: { type: Boolean, default: false },
  newFileName: { type: String, default: '' },
  showNewDirDialog: { type: Boolean, default: false },
  newDirName: { type: String, default: '' },
  itemToRename: { type: Object, default: null },
  renameNewName: { type: String, default: '' },
  itemToDuplicate: { type: Object, default: null },
  duplicateNewName: { type: String, default: '' },
})

const emit = defineEmits([
  'update:showNewFileDialog',
  'update:newFileName',
  'submit-new-file',
  'update:showNewDirDialog',
  'update:newDirName',
  'submit-new-dir',
  'update:itemToRename',
  'update:renameNewName',
  'submit-rename',
  'update:itemToDuplicate',
  'update:duplicateNewName',
  'submit-duplicate',
])
</script>

<template>
  <!-- MODAL: NEW FILE PROMPT -->
  <div
    v-if="showNewFileDialog"
    class="absolute inset-0 bg-black/75 z-30 flex items-center justify-center p-4"
  >
    <div class="bg-[#0b1226] border border-cyan-500/60 rounded-lg p-5 w-full max-w-sm flex flex-col space-y-3 shadow-2xl">
      <div class="text-xs font-bold text-cyan-300 flex items-center gap-2">
        <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="12" y1="5" x2="12" y2="19"/>
          <line x1="5" y1="12" x2="19" y2="12"/>
        </svg>
        <span>Create New File</span>
      </div>
      <div class="text-[11px] text-gray-400">
        Inside: <span class="font-mono text-cyan-200">{{ currentPath }}</span>
      </div>
      <input
        :value="newFileName"
        @input="emit('update:newFileName', $event.target.value)"
        type="text"
        placeholder="filename.txt"
        class="bg-[#030612] border border-cyan-900 rounded px-3 py-1.5 text-xs text-gray-100 focus:outline-none focus:border-cyan-400 font-mono"
        @keydown.enter="emit('submit-new-file')"
        autofocus
      />
      <div class="flex justify-end gap-2 pt-2">
        <button
          type="button"
          @click="emit('update:showNewFileDialog', false)"
          class="px-3 py-1 rounded bg-gray-800 text-gray-300 hover:bg-gray-700 text-xs cursor-pointer"
        >
          Cancel
        </button>
        <button
          type="button"
          @click="emit('submit-new-file')"
          class="px-3 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs cursor-pointer"
        >
          Create
        </button>
      </div>
    </div>
  </div>

  <!-- MODAL: NEW FOLDER PROMPT -->
  <div
    v-if="showNewDirDialog"
    class="absolute inset-0 bg-black/75 z-30 flex items-center justify-center p-4"
  >
    <div class="bg-[#0b1226] border border-cyan-500/60 rounded-lg p-5 w-full max-w-sm flex flex-col space-y-3 shadow-2xl">
      <div class="text-xs font-bold text-cyan-300 flex items-center gap-2">
        <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/>
          <line x1="12" y1="10" x2="12" y2="16"/>
          <line x1="9" y1="13" x2="15" y2="13"/>
        </svg>
        <span>Create New Folder</span>
      </div>
      <div class="text-[11px] text-gray-400">
        Inside: <span class="font-mono text-cyan-200">{{ currentPath }}</span>
      </div>
      <input
        :value="newDirName"
        @input="emit('update:newDirName', $event.target.value)"
        type="text"
        placeholder="folder_name"
        class="bg-[#030612] border border-cyan-900 rounded px-3 py-1.5 text-xs text-gray-100 focus:outline-none focus:border-cyan-400 font-mono"
        @keydown.enter="emit('submit-new-dir')"
        autofocus
      />
      <div class="flex justify-end gap-2 pt-2">
        <button
          type="button"
          @click="emit('update:showNewDirDialog', false)"
          class="px-3 py-1 rounded bg-gray-800 text-gray-300 hover:bg-gray-700 text-xs cursor-pointer"
        >
          Cancel
        </button>
        <button
          type="button"
          @click="emit('submit-new-dir')"
          class="px-3 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs cursor-pointer"
        >
          Create
        </button>
      </div>
    </div>
  </div>

  <!-- MODAL: RENAME PROMPT -->
  <div
    v-if="itemToRename"
    class="absolute inset-0 bg-black/75 z-30 flex items-center justify-center p-4"
  >
    <div class="bg-[#0b1226] border border-cyan-500/60 rounded-lg p-5 w-full max-w-sm flex flex-col space-y-3 shadow-2xl">
      <div class="text-xs font-bold text-cyan-300 flex items-center gap-2">
        <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
          <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
        </svg>
        <span>Rename {{ itemToRename.is_dir ? 'Folder' : 'File' }}</span>
      </div>
      <div class="text-[11px] text-gray-400 truncate">
        Current: <span class="font-mono text-cyan-200">{{ itemToRename.name }}</span>
      </div>
      <input
        :value="renameNewName"
        @input="emit('update:renameNewName', $event.target.value)"
        type="text"
        class="bg-[#030612] border border-cyan-900 rounded px-3 py-1.5 text-xs text-gray-100 focus:outline-none focus:border-cyan-400 font-mono"
        @keydown.enter="emit('submit-rename')"
        autofocus
      />
      <div class="flex justify-end gap-2 pt-2">
        <button
          type="button"
          @click="emit('update:itemToRename', null)"
          class="px-3 py-1 rounded bg-gray-800 text-gray-300 hover:bg-gray-700 text-xs cursor-pointer"
        >
          Cancel
        </button>
        <button
          type="button"
          @click="emit('submit-rename')"
          class="px-3 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs cursor-pointer"
        >
          Rename
        </button>
      </div>
    </div>
  </div>

  <!-- MODAL: DUPLICATE PROMPT -->
  <div
    v-if="itemToDuplicate"
    class="absolute inset-0 bg-black/75 z-30 flex items-center justify-center p-4"
  >
    <div class="bg-[#0b1226] border border-cyan-500/60 rounded-lg p-5 w-full max-w-sm flex flex-col space-y-3 shadow-2xl">
      <div class="text-xs font-bold text-cyan-300 flex items-center gap-2">
        <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M15 12l5 5m-5 0 5-5"/>
          <rect width="12" height="12" x="2" y="2" rx="2"/>
        </svg>
        <span>{{ t('fm_duplicate_title') || 'Duplicate File / Folder' }}</span>
      </div>
      <div class="text-[11px] text-gray-400 truncate">
        Source: <span class="font-mono text-cyan-200">{{ itemToDuplicate.name }}</span>
      </div>
      <input
        :value="duplicateNewName"
        @input="emit('update:duplicateNewName', $event.target.value)"
        type="text"
        class="bg-[#030612] border border-cyan-900 rounded px-3 py-1.5 text-xs text-gray-100 focus:outline-none focus:border-cyan-400 font-mono"
        @keydown.enter="emit('submit-duplicate')"
        autofocus
      />
      <div class="flex justify-end gap-2 pt-2">
        <button
          type="button"
          @click="emit('update:itemToDuplicate', null)"
          class="px-3 py-1 rounded bg-gray-800 text-gray-300 hover:bg-gray-700 text-xs cursor-pointer"
        >
          {{ t('fm_cancel') || 'Cancel' }}
        </button>
        <button
          type="button"
          @click="emit('submit-duplicate')"
          class="px-3 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs cursor-pointer"
        >
          {{ t('fm_duplicate') || 'Duplicate' }}
        </button>
      </div>
    </div>
  </div>
</template>
