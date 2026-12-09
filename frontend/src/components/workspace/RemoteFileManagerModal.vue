<template>
  <div
    v-if="open"
    class="fixed inset-0 z-[10000] flex items-center justify-center bg-black/80 p-4 transition-all"
    :class="{ '!p-0': isFullscreen || isFullWindow }"
    @keydown.esc="handleEsc"
  >
    <div
      class="bg-noc-surface border border-cyan-500/50 shadow-[0_25px_60px_rgba(0,0,0,0.95)] flex flex-col transition-all overflow-hidden font-mono relative"
      :class="[
        isFullscreen || isFullWindow
          ? 'w-full h-full rounded-none border-none'
          : 'w-[95vw] max-w-[1260px] h-[84vh] min-h-[560px] rounded-xl'
      ]"
    >
      <FileManagerHeaderBar
        :server="server"
        :is-full-window="isFullWindow"
        :is-fullscreen="isFullscreen"
        @copy-ip="copyIp"
        @lock="lockFileManager"
        @toggle-full-window="isFullWindow = !isFullWindow"
        @toggle-fullscreen="isFullscreen = !isFullscreen"
        @popout="popoutWindow"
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
        @open-terminal="emit('open-terminal', $event)"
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
  initialPath: { type: String, default: '' }
})

const emit = defineEmits(['close', 'open-terminal', 'lease-expired'])

const isFullWindow = ref(false)
const isFullscreen = ref(false)
const showStorageTriage = ref(false)

let openEditorRef = () => {}
const nav = useFileManagerNav({ props, emit, onOpenEditor: (item) => openEditorRef(item) })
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
  emitTerminalAtPath, openTerminalAtFolder, popoutWindow, handleItemClick, lockFileManager,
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
  if (newVal) loadDirectory(props.initialPath || currentPath.value)
})
useModalEsc(() => props.open, handleEsc)
</script>
