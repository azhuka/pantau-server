<script setup>
import { useI18n } from '../../i18n'

const { t } = useI18n()

defineProps({
  currentPath: { type: String, default: '/' },
  itemToChmod: { type: Object, default: null },
  chmodOctalMode: { type: String, default: '' },
  itemToChown: { type: Object, default: null },
  chownOwner: { type: String, default: '' },
  chownGroup: { type: String, default: '' },
  itemToDelete: { type: Object, default: null },
  showUploadDialog: { type: Boolean, default: false },
  selectedUploadFile: { type: Object, default: null },
  uploading: { type: Boolean, default: false },
})

const emit = defineEmits([
  'update:chmodOctalMode',
  'cancel-chmod',
  'submit-chmod',
  'update:itemToChown',
  'update:chownOwner',
  'update:chownGroup',
  'submit-chown',
  'update:itemToDelete',
  'execute-delete',
  'update:showUploadDialog',
  'file-selected',
  'submit-upload',
])
</script>

<template>
  <!-- MODAL: CHMOD PROMPT -->
  <div
    v-if="itemToChmod"
    class="absolute inset-0 bg-black/75 z-30 flex items-center justify-center p-4"
  >
    <div class="bg-[#0b1226] border border-cyan-500/60 rounded-lg p-5 w-full max-w-sm flex flex-col space-y-3 shadow-2xl">
      <div class="text-xs font-bold text-cyan-300 flex items-center gap-2">
        <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
          <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
        </svg>
        <span>Change Permissions (chmod)</span>
      </div>
      <div class="text-[11px] text-gray-400 truncate">
        Target: <span class="font-mono text-cyan-200">{{ itemToChmod.name }}</span>
      </div>
      <div class="flex items-center gap-2">
        <label class="text-xs text-gray-300">Octal Mode:</label>
        <input
          :value="chmodOctalMode"
          @input="emit('update:chmodOctalMode', $event.target.value)"
          type="text"
          placeholder="0644"
          class="w-24 bg-[#030612] border border-cyan-900 rounded px-2.5 py-1 text-xs text-gray-100 focus:outline-none focus:border-cyan-400 font-mono"
          @keydown.enter="emit('submit-chmod')"
          autofocus
        />
        <span class="text-[11px] text-gray-500 font-mono">e.g. 0644, 0755</span>
      </div>
      <div class="flex justify-end gap-2 pt-2">
        <button
          type="button"
          @click="emit('cancel-chmod')"
          class="px-3 py-1 rounded bg-gray-800 text-gray-300 hover:bg-gray-700 text-xs cursor-pointer"
        >
          Cancel
        </button>
        <button
          type="button"
          @click="emit('submit-chmod')"
          class="px-3 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs cursor-pointer"
        >
          Update Mode
        </button>
      </div>
    </div>
  </div>

  <!-- MODAL: CHOWN -->
  <div
    v-if="itemToChown"
    class="absolute inset-0 bg-black/70 z-30 flex items-center justify-center p-4"
  >
    <div class="bg-[#0b1325] border border-cyan-500/50 rounded-lg p-5 w-full max-w-sm flex flex-col space-y-3 shadow-2xl">
      <div class="text-xs font-bold text-cyan-300">Change Owner (chown)</div>
      <div class="text-[11px] text-gray-400 font-mono truncate">{{ itemToChown.path }}</div>
      <div class="grid grid-cols-2 gap-2">
        <div>
          <label class="block text-[10px] text-gray-400 uppercase mb-1">Owner</label>
          <input
            :value="chownOwner"
            @input="emit('update:chownOwner', $event.target.value)"
            type="text"
            placeholder="e.g. www-data"
            class="w-full bg-[#030612] border border-cyan-900 rounded px-2.5 py-1 text-xs text-gray-100 focus:outline-none focus:border-cyan-400 font-mono"
            @keydown.enter="emit('submit-chown')"
            autofocus
          />
        </div>
        <div>
          <label class="block text-[10px] text-gray-400 uppercase mb-1">Group (optional)</label>
          <input
            :value="chownGroup"
            @input="emit('update:chownGroup', $event.target.value)"
            type="text"
            placeholder="e.g. www-data"
            class="w-full bg-[#030612] border border-cyan-900 rounded px-2.5 py-1 text-xs text-gray-100 focus:outline-none focus:border-cyan-400 font-mono"
            @keydown.enter="emit('submit-chown')"
          />
        </div>
      </div>
      <div class="flex justify-end gap-2 pt-2">
        <button
          type="button"
          @click="emit('update:itemToChown', null)"
          class="px-3 py-1 rounded bg-gray-800 text-gray-300 hover:bg-gray-700 text-xs cursor-pointer"
        >
          Cancel
        </button>
        <button
          type="button"
          @click="emit('submit-chown')"
          class="px-3 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs cursor-pointer"
        >
          Update Owner
        </button>
      </div>
    </div>
  </div>

  <!-- MODAL: DELETE CONFIRMATION -->
  <div
    v-if="itemToDelete"
    class="absolute inset-0 bg-black/75 z-30 flex items-center justify-center p-4"
  >
    <div class="bg-[#130d14] border border-rose-500/60 rounded-lg p-5 w-full max-w-sm flex flex-col space-y-3 shadow-2xl">
      <div class="text-xs font-bold text-rose-400 flex items-center gap-2">
        <svg class="w-4 h-4 text-rose-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
          <line x1="12" y1="9" x2="12" y2="13"/>
          <line x1="12" y1="17" x2="12.01" y2="17"/>
        </svg>
        <span>Confirm Deletion</span>
      </div>
      <div class="text-xs text-gray-300">
        Are you sure you want to delete this {{ itemToDelete.is_dir ? 'folder and all its contents' : 'file' }}?
      </div>
      <div class="font-mono text-xs text-rose-300 bg-rose-950/40 p-2 rounded border border-rose-900 break-all">
        {{ itemToDelete.path }}
      </div>
      <div class="flex justify-end gap-2 pt-2">
        <button
          type="button"
          @click="emit('update:itemToDelete', null)"
          class="px-3 py-1 rounded bg-gray-800 text-gray-300 hover:bg-gray-700 text-xs cursor-pointer"
        >
          {{ t('fm_cancel') || 'Cancel' }}
        </button>
        <button
          type="button"
          @click="emit('execute-delete')"
          class="px-3 py-1 rounded bg-rose-600 hover:bg-rose-500 text-white font-bold text-xs cursor-pointer"
        >
          Delete Permanently
        </button>
      </div>
    </div>
  </div>

  <!-- MODAL: UPLOAD FILE -->
  <div
    v-if="showUploadDialog"
    class="absolute inset-0 bg-black/75 z-30 flex items-center justify-center p-4"
  >
    <div class="bg-[#0b1226] border border-cyan-500/60 rounded-lg p-5 w-full max-w-sm flex flex-col space-y-3 shadow-2xl">
      <div class="text-xs font-bold text-cyan-300 flex items-center gap-2">
        <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
          <polyline points="17 8 12 3 7 8"/>
          <line x1="12" y1="3" x2="12" y2="15"/>
        </svg>
        <span>{{ t('fm_upload_title') || 'Upload File to Server' }}</span>
      </div>
      <div class="text-[11px] text-gray-400">
        Destination: <span class="font-mono text-cyan-200">{{ currentPath }}</span>
      </div>
      <div class="border-2 border-dashed border-gray-700 hover:border-cyan-500/60 rounded p-4 text-center cursor-pointer bg-[#02040a]">
        <input
          type="file"
          @change="emit('file-selected', $event)"
          class="text-xs text-gray-300 file:mr-2 file:py-1 file:px-2 file:rounded file:border-0 file:text-xs file:bg-cyan-950 file:text-cyan-300 cursor-pointer w-full"
        />
      </div>
      <div v-if="selectedUploadFile" class="text-[11px] text-gray-300 font-mono truncate">
        {{ selectedUploadFile.name }} ({{ selectedUploadFile.size }} bytes)
      </div>
      <div class="flex justify-end gap-2 pt-2">
        <button
          type="button"
          @click="emit('update:showUploadDialog', false)"
          class="px-3 py-1 rounded bg-gray-800 text-gray-300 hover:bg-gray-700 text-xs cursor-pointer"
        >
          {{ t('fm_cancel') || 'Cancel' }}
        </button>
        <button
          type="button"
          @click="emit('submit-upload')"
          :disabled="!selectedUploadFile || uploading"
          :title="!selectedUploadFile ? 'Select a file to upload first' : (uploading ? 'Uploading file...' : 'Upload file to server')"
          class="px-3 py-1 rounded bg-cyan-600 hover:bg-cyan-500 disabled:opacity-40 disabled:cursor-not-allowed text-white font-bold text-xs cursor-pointer flex items-center gap-1"
        >
          <span>{{ uploading ? 'Uploading...' : (t('fm_upload') || 'Upload') }}</span>
        </button>
      </div>
    </div>
  </div>
</template>
