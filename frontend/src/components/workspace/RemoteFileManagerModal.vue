<template>
  <div
    v-if="open"
    v-show="!isMinimized"
    class="fixed inset-0 z-[10000] flex items-center justify-center bg-black/80 p-4 transition-all"
    :class="{ '!p-0': isFullWindow }"
    @keydown.esc="handleEsc"
  >
    <div
      class="bg-noc-surface border border-cyan-500/50 shadow-[0_25px_60px_rgba(0,0,0,0.95)] flex flex-col transition-all overflow-hidden font-mono relative"
      :class="[
        isFullWindow
          ? 'w-full h-full rounded-none border-none'
          : 'w-[95vw] max-w-[1260px] h-[84vh] min-h-[560px] rounded-xl'
      ]"
    >
      <FileManagerHeaderBar
        :server="server"
        :is-full-window="isFullWindow"
        :lease-seconds="leaseSeconds"
        @copy-ip="copyIp"
        @lock="lockFileManager"
        @minimize="isMinimized = true"
        @toggle-full-window="isFullWindow = !isFullWindow"
        @close="emit('close')"
      />

      <FileManagerNavBar
        :history-index="historyIndex"
        :history-stack-length="historyStack.length"
        :current-path="currentPath"
        :loading="loading"
        v-model:is-manual-path-input="isManualPathInput"
        v-model:manual-path-input-value="manualPathInputValue"
        :breadcrumb-segments="breadcrumbSegments"
        :bookmarks="bookmarks"
        @go-back="goBack"
        @go-forward="goForward"
        @navigate-up="navigateUp"
        @load-directory="loadDirectory"
        @refresh="refreshCurrent"
        @submit-manual-path="submitManualPath"
        @toggle-manual-path="toggleManualPathInput"
        @open-terminal-at-path="emitTerminalAtPath"
      />

      <FileManagerActionBar
        :current-path="currentPath"
        :clipboard="clipboard"
        v-model:search-filter="searchFilter"
        :selected-count="selectedPaths.length"
        :feedback-msg="feedbackMsg"
        @new-file="showNewFileDialog = true"
        @new-dir="showNewDirDialog = true"
        @open-upload="openUploadModal"
        @open-storage-triage="showStorageTriage = true"
        @open-terminal="handleOpenTerminalFromFm"
        @paste-clipboard="pasteClipboard"
        @clear-clipboard="clearClipboard"
        @clear-selection="clearSelection"
        @open-batch-chmod="openBatchChmodModal"
        @confirm-bulk-delete="confirmBulkDelete"
        @dismiss-feedback="feedbackMsg = null"
      />

      <FileManagerTable
        :current-path="currentPath"
        :filtered-items="filteredItems"
        :loading="loading"
        :search-filter="searchFilter"
        :is-all-selected="isAllSelected"
        :is-selected="isSelected"
        :is-cut="isCut"
        :active-dropdown-path="activeDropdownPath"
        :dropdown-position-style="dropdownPositionStyle"
        @toggle-select-all="toggleSelectAll"
        @toggle-select="toggleSelect"
        @navigate-up="navigateUp"
        @item-click="handleItemClick"
        @toggle-dropdown="toggleDropdown"
        @close-dropdown="closeDropdown"
        @open-editor="openEditor"
        @download="downloadFile"
        @open-terminal-at-folder="openTerminalAtFolder"
        @copy="copyItem"
        @duplicate="openDuplicateModal"
        @cut="cutItem"
        @chmod="openChmodModal"
        @chown="openChownModal"
        @rename="openRenameModal"
        @delete="confirmDeleteItem"
      />

      <!-- Status Bar Footer -->
      <div class="bg-noc-void border-t border-cyan-500/20 px-3 py-1 flex items-center justify-between text-[11px] text-gray-400 select-none">
        <div class="flex items-center gap-2">
          <span>{{ summaryStats }}</span>
        </div>
        <div class="flex items-center gap-2 text-cyan-400/80 font-mono">
          <span>Path: {{ currentPath }}</span>
        </div>
      </div>

      <FileManagerCreateRenameModals
        :current-path="currentPath"
        v-model:show-new-file-dialog="showNewFileDialog"
        v-model:new-file-name="newFileName"
        v-model:show-new-dir-dialog="showNewDirDialog"
        v-model:new-dir-name="newDirName"
        v-model:item-to-rename="itemToRename"
        v-model:rename-new-name="renameNewName"
        v-model:item-to-duplicate="itemToDuplicate"
        v-model:duplicate-new-name="duplicateNewName"
        @submit-new-file="submitNewFile"
        @submit-new-dir="submitNewDir"
        @submit-rename="submitRename"
        @submit-duplicate="submitDuplicate"
      />

      <FileManagerPermissionsUploadModals
        :current-path="currentPath"
        :item-to-chmod="itemToChmod"
        v-model:chmod-octal-mode="chmodOctalMode"
        v-model:item-to-chown="itemToChown"
        v-model:chown-owner="chownOwner"
        v-model:chown-group="chownGroup"
        v-model:item-to-delete="itemToDelete"
        v-model:show-upload-dialog="showUploadDialog"
        :selected-upload-file="selectedUploadFile"
        :uploading="uploading"
        @cancel-chmod="itemToChmod = null; isBatchChmod = false"
        @submit-chmod="submitChmod"
        @submit-chown="submitChown"
        @execute-delete="executeDeleteItem"
        @file-selected="onFileSelected"
        @submit-upload="submitUpload"
      />

      <FileManagerTextEditorOverlay
        :editing-file="editingFile"
        v-model="editorContent"
        :editor-line-count="editorLineCount"
        :saving-file="savingFile"
        @save="saveEditor"
        @close="closeEditor"
      />
    </div>
    <StorageTriageModal
      :is-open="showStorageTriage"
      :server-id="server?.id"
      :mount-path="currentPath || '/'"
      @close="showStorageTriage = false"
      @updated="refreshCurrent"
    />
  </div>
  <!-- Minimized File Manager Dock Chip -->
  <div
    v-if="open && isMinimized"
    class="fixed bottom-4 right-4 z-[10000] flex items-center gap-2.5 px-3 py-2 rounded-lg bg-noc-card border border-cyan-500/60 shadow-[0_10px_30px_rgba(0,0,0,0.85)] font-mono text-xs select-none"
  >
    <button
      type="button"
      @click="isMinimized = false"
      class="flex items-center gap-2 text-cyan-300 hover:text-white cursor-pointer transition"
      title="Restore File Manager"
    >
      <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/>
      </svg>
      <span class="font-bold uppercase tracking-wider">{{ server?.hostname || 'Host' }}</span>
      <span class="text-[11px] text-gray-400 max-w-[160px] truncate">{{ currentPath }}</span>
    </button>
    <button
      type="button"
      @click="isMinimized = false"
      class="p-1 rounded text-gray-400 hover:text-cyan-300 hover:bg-gray-800 cursor-pointer transition"
      title="Restore"
      aria-label="Restore"
    >
      <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <polyline points="15 3 21 3 21 9"/><line x1="21" y1="3" x2="14" y2="10"/>
      </svg>
    </button>
    <button
      type="button"
      @click="emit('close')"
      class="p-1 rounded text-gray-400 hover:text-rose-400 hover:bg-rose-950/60 cursor-pointer transition"
      title="Close"
      aria-label="Close"
    >
      <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
        <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
      </svg>
    </button>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useModalEsc } from '../../utils/useModalEsc'
import { useFileManagerNav } from '../../utils/useFileManagerNav'
import { useFileManagerOps } from '../../utils/useFileManagerOps'
import StorageTriageModal from './StorageTriageModal.vue'
import FileManagerHeaderBar from './FileManagerHeaderBar.vue'
import FileManagerTextEditorOverlay from './FileManagerTextEditorOverlay.vue'
import FileManagerCreateRenameModals from './FileManagerCreateRenameModals.vue'
import FileManagerPermissionsUploadModals from './FileManagerPermissionsUploadModals.vue'
import FileManagerNavBar from './FileManagerNavBar.vue'
import FileManagerActionBar from './FileManagerActionBar.vue'
import FileManagerTable from './FileManagerTable.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  server: { type: Object, default: () => ({}) },
  initialPath: { type: String, default: '' },
  leaseSeconds: { type: Number, default: 0 }
})

const emit = defineEmits(['close', 'open-terminal', 'lease-expired'])

const isFullWindow = ref(false)
const isMinimized = ref(false)
const showStorageTriage = ref(false)

let openEditorRef = () => {}
const nav = useFileManagerNav({ props, emit, onOpenEditor: (item) => openEditorRef(item), onMinimize: () => { isMinimized.value = true } })
const ops = useFileManagerOps({
  props,
  currentPath: nav.currentPath,
  selectedPaths: nav.selectedPaths,
  notify: nav.notify,
  loadDirectory: nav.loadDirectory,
  onLeaseExpired: () => emit('lease-expired'),
})
openEditorRef = ops.openEditor

const {
  currentPath, loading, searchFilter, historyStack, historyIndex,
  selectedPaths, isManualPathInput, manualPathInputValue, feedbackMsg,
  activeDropdownPath, dropdownPositionStyle, bookmarks,
  breadcrumbSegments, filteredItems, isAllSelected, summaryStats,
  copyIp, isSelected, toggleSelect, toggleSelectAll, clearSelection,
  closeDropdown, toggleDropdown, loadDirectory, goBack, goForward, navigateUp,
  refreshCurrent, toggleManualPathInput, submitManualPath,
  emitTerminalAtPath, openTerminalAtFolder, handleItemClick, lockFileManager,
} = nav

const {
  showNewFileDialog, newFileName, showNewDirDialog, newDirName,
  itemToRename, renameNewName, itemToChmod, isBatchChmod, chmodOctalMode,
  itemToChown, chownOwner, chownGroup, itemToDelete,
  editingFile, editorContent, savingFile, editorLineCount,
  clipboard, itemToDuplicate, duplicateNewName,
  showUploadDialog, selectedUploadFile, uploading,
  copyItem, cutItem, isCut, clearClipboard, pasteClipboard,
  openDuplicateModal, submitDuplicate, openUploadModal, onFileSelected, submitUpload,
  submitNewFile, submitNewDir, openRenameModal, submitRename,
  openChmodModal, openBatchChmodModal, submitChmod, openChownModal, submitChown,
  confirmDeleteItem, executeDeleteItem, confirmBulkDelete,
  openEditor, saveEditor, closeEditor, downloadFile,
} = ops

function handleOpenTerminalFromFm(payload) {
  isMinimized.value = true
  emit('open-terminal', payload)
}

function handleEsc() {
  if (editingFile.value) closeEditor()
  else if (activeDropdownPath.value) closeDropdown()
  else if (itemToChown.value) itemToChown.value = null
  else if (itemToDuplicate.value) itemToDuplicate.value = null
  else if (showUploadDialog.value) showUploadDialog.value = false
  else if (itemToRename.value) itemToRename.value = null
  else if (itemToChmod.value) itemToChmod.value = null
  else if (showNewFileDialog.value) showNewFileDialog.value = false
  else if (showNewDirDialog.value) showNewDirDialog.value = false
  else if (itemToDelete.value) itemToDelete.value = null
  else if (selectedPaths.value.length > 0) clearSelection()
  else emit('close')
}

watch(() => props.open, (newVal) => {
  if (newVal) {
    isMinimized.value = false
    loadDirectory(props.initialPath || currentPath.value)
  }
})
useModalEsc(() => props.open && !isMinimized.value, handleEsc)
</script>
