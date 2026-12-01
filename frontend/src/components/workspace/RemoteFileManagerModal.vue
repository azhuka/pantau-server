<template>
  <div
    v-if="open"
    class="fixed inset-0 z-[10000] flex items-center justify-center bg-black/80 backdrop-blur-sm p-4 transition-all"
    :class="{ '!p-0': isFullscreen || isFullWindow }"
    @keydown.esc="handleEsc"
  >
    <div
      class="bg-[#070b16] border border-cyan-500/50 shadow-[0_25px_60px_rgba(0,0,0,0.95)] flex flex-col transition-all overflow-hidden font-mono relative"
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
      <div class="bg-[#050811] border-t border-cyan-500/20 px-3 py-1 flex items-center justify-between text-[11px] text-gray-400 select-none">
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
import { useModalEsc } from '../../utils/useModalEsc'
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../../i18n'
import { confirmAction } from '../../utils/useToast'
import StorageTriageModal from './StorageTriageModal.vue'
import FileManagerHeaderBar from './FileManagerHeaderBar.vue'
import FileManagerTextEditorOverlay from './FileManagerTextEditorOverlay.vue'
import FileManagerCreateRenameModals from './FileManagerCreateRenameModals.vue'
import FileManagerPermissionsUploadModals from './FileManagerPermissionsUploadModals.vue'
import FileManagerNavBar from './FileManagerNavBar.vue'
import FileManagerActionBar from './FileManagerActionBar.vue'
import FileManagerTable from './FileManagerTable.vue'

const { t } = useI18n()

const props = defineProps({
  open: { type: Boolean, default: false },
  server: { type: Object, default: () => ({}) }
})

const emit = defineEmits(['close', 'open-terminal'])

// Window state
const isFullWindow = ref(false)
const isFullscreen = ref(false)

// Navigation state
const currentPath = ref('/root')
const loading = ref(false)
const items = ref([])
const searchFilter = ref('')
const historyStack = ref([])
const historyIndex = ref(-1)

// Selection state
const selectedPaths = ref([])

// Address bar manual input
const isManualPathInput = ref(false)
const manualPathInputValue = ref('')
const manualPathInputRef = ref(null)

// Actions & Dialogs state
const showNewFileDialog = ref(false)
const newFileName = ref('')
const showNewDirDialog = ref(false)
const newDirName = ref('')
const itemToRename = ref(null)
const renameNewName = ref('')
const itemToChmod = ref(null)
const isBatchChmod = ref(false)
const chmodOctalMode = ref('0644')
const itemToChown = ref(null)
const chownOwner = ref('root')
const chownGroup = ref('')
const itemToDelete = ref(null)
const feedbackMsg = ref(null)

// Dropdown Action Menu state
const activeDropdownPath = ref(null)
const dropdownPositionStyle = ref({})

// Editor state
const editingFile = ref(null)
const editorContent = ref('')
const savingFile = ref(false)

// Dynamic bookmarks physically discovered from server
const bookmarks = ref([])

// Clipboard state (copy / cut / paste)
const clipboard = ref(null) // { mode: 'copy'|'cut', items: string[], sourceDir: string }

// Duplicate Modal state
const itemToDuplicate = ref(null)
const duplicateNewName = ref('')

// Upload Modal state
const showUploadDialog = ref(false)
const showStorageTriage = ref(false)
const selectedUploadFile = ref(null)
const uploadFileInputRef = ref(null)
const uploading = ref(false)

const breadcrumbSegments = computed(() => {
  if (!currentPath.value || currentPath.value === '/') return []
  const parts = currentPath.value.split('/').filter(Boolean)
  let accum = ''
  return parts.map(p => {
    accum += '/' + p
    return { name: p, path: accum }
  })
})

const filteredItems = computed(() => {
  // Exclude raw .. if returned from backend, since we handle Parent row explicitly at top
  const list = items.value.filter(i => i.name !== '.. (parent)' && i.name !== '..')
  if (!searchFilter.value) return list
  const q = searchFilter.value.toLowerCase()
  return list.filter(i => i.name.toLowerCase().includes(q))
})

const isAllSelected = computed(() => {
  if (filteredItems.value.length === 0) return false
  return filteredItems.value.every(i => selectedPaths.value.includes(i.path))
})

const summaryStats = computed(() => {
  const dirs = filteredItems.value.filter(i => i.is_dir).length
  const files = filteredItems.value.filter(i => !i.is_dir).length
  return `${filteredItems.value.length} items (${dirs} folders, ${files} files)`
})

const editorLineCount = computed(() => {
  return (editorContent.value.match(/\n/g) || []).length + 1
})

function notify(text, type = 'success') {
  feedbackMsg.value = { text, type }
  setTimeout(() => {
    if (feedbackMsg.value?.text === text) feedbackMsg.value = null
  }, 3500)
}

function copyIp(ip) {
  if (!ip) return
  navigator.clipboard.writeText(ip).then(() => {
    notify(`IP ${ip} copied to clipboard!`)
  })
}

function handleEsc() {
  if (editingFile.value) {
    closeEditor()
  } else if (activeDropdownPath.value) {
    closeDropdown()
  } else if (itemToChown.value) {
    itemToChown.value = null
  } else if (itemToDuplicate.value) {
    itemToDuplicate.value = null
  } else if (showUploadDialog.value) {
    showUploadDialog.value = false
  } else if (itemToRename.value) {
    itemToRename.value = null
  } else if (itemToChmod.value) {
    itemToChmod.value = null
  } else if (showNewFileDialog.value) {
    showNewFileDialog.value = false
  } else if (showNewDirDialog.value) {
    showNewDirDialog.value = false
  } else if (itemToDelete.value) {
    itemToDelete.value = null
  } else if (selectedPaths.value.length > 0) {
    clearSelection()
  } else {
    emit('close')
  }
}

// Selection handling
function isSelected(path) {
  return selectedPaths.value.includes(path)
}

function toggleSelect(path) {
  const idx = selectedPaths.value.indexOf(path)
  if (idx >= 0) {
    selectedPaths.value.splice(idx, 1)
  } else {
    selectedPaths.value.push(path)
  }
}

function toggleSelectAll() {
  if (isAllSelected.value) {
    selectedPaths.value = []
  } else {
    selectedPaths.value = filteredItems.value.map(i => i.path)
  }
}

function clearSelection() {
  selectedPaths.value = []
}

// Dropdown Action Menu with Dynamic Drop-Up / Drop-Down
function toggleDropdown(path, event) {
  if (activeDropdownPath.value === path) {
    closeDropdown()
    return
  }
  activeDropdownPath.value = path
  if (event && event.currentTarget) {
    const rect = event.currentTarget.getBoundingClientRect()
    const spaceBelow = window.innerHeight - rect.bottom
    const spaceAbove = rect.top
    const estimatedMenuHeight = 310

    // If space below is insufficient and space above has more room, open upwards!
    if (spaceBelow < estimatedMenuHeight && spaceAbove > spaceBelow) {
      dropdownPositionStyle.value = {
        bottom: `${window.innerHeight - rect.top + 4}px`,
        right: `${Math.max(8, window.innerWidth - rect.right)}px`,
        maxHeight: `${Math.min(420, spaceAbove - 16)}px`
      }
    } else {
      dropdownPositionStyle.value = {
        top: `${rect.bottom + 4}px`,
        right: `${Math.max(8, window.innerWidth - rect.right)}px`,
        maxHeight: `${Math.min(420, spaceBelow - 16)}px`
      }
    }
  }
}

function closeDropdown() {
  activeDropdownPath.value = null
}

function handleClickOutside(e) {
  if (activeDropdownPath.value && !e.target.closest('.noc-act-dropdown') && !e.target.closest('.noc-act-dropdown-menu')) {
    closeDropdown()
  }
}

// Clipboard methods (Copy / Cut / Paste)
function copyItem(item) {
  clipboard.value = {
    mode: 'copy',
    items: [item.path],
    sourceDir: currentPath.value
  }
  notify(`Copied to clipboard: ${item.name}`)
}

function cutItem(item) {
  clipboard.value = {
    mode: 'cut',
    items: [item.path],
    sourceDir: currentPath.value
  }
  notify(`Cut to clipboard: ${item.name}`)
}

function isCut(path) {
  return clipboard.value?.mode === 'cut' && clipboard.value?.items?.includes(path)
}

function clearClipboard() {
  clipboard.value = null
}

async function pasteClipboard() {
  if (!clipboard.value || !clipboard.value.items || clipboard.value.items.length === 0) return
  const isCutMode = clipboard.value.mode === 'cut'
  const endpoint = isCutMode ? `/api/servers/${props.server.id}/files/move` : `/api/servers/${props.server.id}/files/copy`
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({
        sources: clipboard.value.items,
        destination: currentPath.value
      })
    })
    const data = await res.json()
    if (data.ok) {
      notify(`Pasted ${clipboard.value.items.length} item(s) successfully`)
      if (isCutMode) {
        clipboard.value = null
      }
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to paste items', 'error')
    }
  } catch (err) {
    notify('Error pasting items: ' + err.message, 'error')
  }
}

// Duplicate methods
function openDuplicateModal(item) {
  itemToDuplicate.value = item
  const now = new Date()
  const pad = n => String(n).padStart(2, '0')
  const ts = `${now.getFullYear()}${pad(now.getMonth()+1)}${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}`
  if (!item.is_dir && item.name.includes('.') && !item.name.startsWith('.')) {
    const lastDot = item.name.lastIndexOf('.')
    const base = item.name.substring(0, lastDot)
    const ext = item.name.substring(lastDot)
    duplicateNewName.value = `${base}_${ts}${ext}`
  } else {
    duplicateNewName.value = `${item.name}_${ts}`
  }
}

async function submitDuplicate() {
  if (!itemToDuplicate.value) return
  const targetName = duplicateNewName.value.trim()
  if (!targetName) return
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/duplicate`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({
        source: itemToDuplicate.value.path,
        target_name: targetName
      })
    })
    const data = await res.json()
    if (data.ok) {
      notify(`Duplicated to ${targetName}`)
      itemToDuplicate.value = null
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to duplicate item', 'error')
    }
  } catch (err) {
    notify('Error duplicating: ' + err.message, 'error')
  }
}

// Upload methods
function openUploadModal() {
  selectedUploadFile.value = null
  showUploadDialog.value = true
}

function onFileSelected(e) {
  const files = e.target.files
  if (files && files.length > 0) {
    selectedUploadFile.value = files[0]
  }
}

async function submitUpload() {
  if (!selectedUploadFile.value) return
  uploading.value = true
  const token = localStorage.getItem('pantau_token')
  const formData = new FormData()
  formData.append('destination', currentPath.value)
  formData.append('file', selectedUploadFile.value)

  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/upload`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`
      },
      body: formData
    })
    const data = await res.json()
    if (data.ok) {
      notify(`Uploaded ${selectedUploadFile.value.name} successfully`)
      showUploadDialog.value = false
      selectedUploadFile.value = null
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to upload file', 'error')
    }
  } catch (err) {
    notify('Error uploading file: ' + err.message, 'error')
  } finally {
    uploading.value = false
  }
}

onMounted(() => {
  window.addEventListener('click', handleClickOutside)
  window.addEventListener('scroll', closeDropdown, true)
  window.addEventListener('resize', closeDropdown)
})

onUnmounted(() => {
  window.removeEventListener('click', handleClickOutside)
  window.removeEventListener('scroll', closeDropdown, true)
  window.removeEventListener('resize', closeDropdown)
})

async function loadDirectory(path = currentPath.value, pushToHistory = true) {
  if (!props.server?.id) return
  loading.value = true
  closeDropdown()
  selectedPaths.value = []
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files?path=${encodeURIComponent(path)}`, {
      headers: { Authorization: `Bearer ${token}` }
    })
    const data = await res.json()
    if (data.ok) {
      currentPath.value = data.path
      items.value = data.items || []
      isManualPathInput.value = false
      if (data.bookmarks && Array.isArray(data.bookmarks)) {
        bookmarks.value = data.bookmarks
      }
      if (pushToHistory) {
        if (historyIndex.value < historyStack.value.length - 1) {
          historyStack.value = historyStack.value.slice(0, historyIndex.value + 1)
        }
        historyStack.value.push(data.path)
        historyIndex.value = historyStack.value.length - 1
      }
    } else {
      notify(data.detail || 'Failed to list directory', 'error')
    }
  } catch (err) {
    notify('Network error: ' + err.message, 'error')
  } finally {
    loading.value = false
  }
}

function goBack() {
  if (historyIndex.value > 0) {
    historyIndex.value--
    loadDirectory(historyStack.value[historyIndex.value], false)
  }
}

function goForward() {
  if (historyIndex.value < historyStack.value.length - 1) {
    historyIndex.value++
    loadDirectory(historyStack.value[historyIndex.value], false)
  }
}

function navigateUp() {
  if (currentPath.value === '/' || !currentPath.value) return
  const parts = currentPath.value.split('/').filter(Boolean)
  parts.pop()
  const parent = '/' + parts.join('/')
  loadDirectory(parent)
}

function refreshCurrent() {
  loadDirectory(currentPath.value, false)
}

function toggleManualPathInput() {
  isManualPathInput.value = !isManualPathInput.value
  if (isManualPathInput.value) {
    manualPathInputValue.value = currentPath.value
    nextTick(() => manualPathInputRef.value?.focus())
  }
}

function submitManualPath() {
  const path = manualPathInputValue.value.trim()
  if (path) {
    loadDirectory(path)
  }
}

function emitTerminalAtPath() {
  notify(`Launching Web Terminal at ${currentPath.value}...`, 'success')
  emit('open-terminal', {
    ...props.server,
    workingDirectory: currentPath.value
  })
}

function openTerminalAtFolder(item) {
  notify(`Launching Web Terminal at ${item.path}...`, 'success')
  emit('open-terminal', {
    ...props.server,
    workingDirectory: item.path
  })
}

function popoutWindow() {
  window.open(
    `/?standalone=files&sid=${props.server.id}`,
    `pantau_fm_${props.server.id}`,
    'popup=yes,width=1220,height=820,menubar=no,toolbar=no,status=no'
  )
}

// Navigating via click: clicking folder enters directory; clicking file opens editor
function handleItemClick(item) {
  if (item.is_dir) {
    loadDirectory(item.path)
  } else {
    openEditor(item)
  }
}

async function submitNewFile() {
  const name = newFileName.value.trim()
  if (!name) return
  const token = localStorage.getItem('pantau_token')
  const newPath = (currentPath.value.endsWith('/') ? currentPath.value : currentPath.value + '/') + name
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/touch`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({ path: newPath })
    })
    const data = await res.json()
    if (data.ok) {
      showNewFileDialog.value = false
      newFileName.value = ''
      notify(`File ${name} created`)
      await loadDirectory(currentPath.value, false)
      openEditor({ name, path: newPath, is_dir: false })
    } else {
      notify(data.detail || 'Failed to create file', 'error')
    }
  } catch (err) {
    notify('Error creating file: ' + err.message, 'error')
  }
}

async function submitNewDir() {
  const name = newDirName.value.trim()
  if (!name) return
  const token = localStorage.getItem('pantau_token')
  const newPath = (currentPath.value.endsWith('/') ? currentPath.value : currentPath.value + '/') + name
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/mkdir`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({ path: newPath })
    })
    const data = await res.json()
    if (data.ok) {
      showNewDirDialog.value = false
      newDirName.value = ''
      notify(`Folder ${name} created`)
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to create folder', 'error')
    }
  } catch (err) {
    notify('Error creating folder: ' + err.message, 'error')
  }
}

// Rename
function openRenameModal(item) {
  itemToRename.value = item
  renameNewName.value = item.name
}

async function submitRename() {
  if (!itemToRename.value) return
  const newName = renameNewName.value.trim()
  if (!newName || newName === itemToRename.value.name) {
    itemToRename.value = null
    return
  }
  const token = localStorage.getItem('pantau_token')
  const dir = currentPath.value.endsWith('/') ? currentPath.value : currentPath.value + '/'
  const newPath = dir + newName

  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/rename`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({
        old_path: itemToRename.value.path,
        new_path: newPath
      })
    })
    const data = await res.json()
    if (data.ok) {
      notify(`Renamed to ${newName}`)
      itemToRename.value = null
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to rename', 'error')
    }
  } catch (err) {
    notify('Error renaming: ' + err.message, 'error')
  }
}

// Lock session
async function lockFileManager() {
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/lock`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` }
    })
    if (!res.ok) console.warn('Failed to lock file manager session:', res.status)
  } catch (err) {
    console.warn('Failed to lock file manager session:', err)
  }
  emit('close')
}

// Chmod (Single & Batch)
function openChmodModal(item) {
  isBatchChmod.value = false
  itemToChmod.value = item
  chmodOctalMode.value = item.is_dir ? '0755' : '0644'
}

function openBatchChmodModal() {
  if (selectedPaths.value.length === 0) return
  isBatchChmod.value = true
  itemToChmod.value = { name: `${selectedPaths.value.length} selected items`, path: `${selectedPaths.value.length} selected items` }
  chmodOctalMode.value = '0644'
}

async function submitChmod() {
  if (!itemToChmod.value) return
  const mode = chmodOctalMode.value.trim()
  if (!mode) return
  const token = localStorage.getItem('pantau_token')
  try {
    const endpoint = isBatchChmod.value
      ? `/api/servers/${props.server.id}/files/batch-chmod`
      : `/api/servers/${props.server.id}/files/chmod`
    const payload = isBatchChmod.value
      ? { paths: selectedPaths.value, mode }
      : { path: itemToChmod.value.path, mode }
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(payload)
    })
    const data = await res.json().catch(() => ({}))
    if (res.ok && data.ok) {
      notify(`Permissions updated to ${mode}`)
      itemToChmod.value = null
      isBatchChmod.value = false
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to update permissions', 'error')
    }
  } catch (err) {
    notify('Error updating permissions: ' + err.message, 'error')
  }
}

// Chown
function openChownModal(item) {
  itemToChown.value = item
  chownOwner.value = item.owner || 'root'
  chownGroup.value = item.group || ''
}

async function submitChown() {
  if (!itemToChown.value) return
  const owner = chownOwner.value.trim()
  const group = chownGroup.value.trim()
  if (!owner) return
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/chown`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({
        path: itemToChown.value.path,
        owner,
        group: group || null
      })
    })
    const data = await res.json().catch(() => ({}))
    if (res.ok && data.ok) {
      notify(`Ownership updated to ${group ? `${owner}:${group}` : owner}`)
      itemToChown.value = null
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to update ownership', 'error')
    }
  } catch (err) {
    notify('Error updating ownership: ' + err.message, 'error')
  }
}

// Delete
function confirmDeleteItem(item) {
  itemToDelete.value = item
}

async function executeDeleteItem() {
  if (!itemToDelete.value) return
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/rm`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({ path: itemToDelete.value.path })
    })
    const data = await res.json()
    if (data.ok) {
      notify(`Deleted: ${itemToDelete.value.name}`)
      itemToDelete.value = null
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to delete item', 'error')
    }
  } catch (err) {
    notify('Error deleting item: ' + err.message, 'error')
  }
}

// Bulk Delete (Atomic Batch RPC)
async function confirmBulkDelete() {
  if (selectedPaths.value.length === 0) return
  const count = selectedPaths.value.length
  const ok = await confirmAction({
    title: 'Delete Selected Items',
    message: `Are you sure you want to delete ${count} selected items?`,
    confirmText: 'Delete',
    variant: 'danger',
  })
  if (!ok) return

  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/batch-rm`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({ paths: selectedPaths.value })
    })
    const data = await res.json().catch(() => ({}))
    if (res.ok && data.ok) {
      notify(`Deleted ${data.count ?? count} items`)
      selectedPaths.value = []
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to delete selected items', 'error')
    }
  } catch (err) {
    notify('Error deleting selected items: ' + err.message, 'error')
  }
}

// Editor
async function openEditor(item) {
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/content?path=${encodeURIComponent(item.path)}`, {
      headers: { Authorization: `Bearer ${token}` }
    })
    const data = await res.json()
    if (data.ok) {
      editingFile.value = item
      editorContent.value = data.content
    } else {
      notify(data.detail || 'Unable to open file in editor', 'error')
    }
  } catch (err) {
    notify('Error reading file: ' + err.message, 'error')
  }
}

async function saveEditor() {
  if (!editingFile.value || savingFile.value) return
  savingFile.value = true
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${props.server.id}/files/save`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({
        path: editingFile.value.path,
        content: editorContent.value,
        make_backup: true
      })
    })
    const data = await res.json()
    if (data.ok) {
      notify(`Saved ${editingFile.value.name}` + (data.backup_created ? ' (.bak created)' : ''))
      await loadDirectory(currentPath.value, false)
    } else {
      notify(data.detail || 'Failed to save file', 'error')
    }
  } catch (err) {
    notify('Error saving file: ' + err.message, 'error')
  } finally {
    savingFile.value = false
  }
}

function closeEditor() {
  editingFile.value = null
}

function downloadFile(item) {
  const token = localStorage.getItem('pantau_token')
  const url = `/api/servers/${props.server.id}/files/download?path=${encodeURIComponent(item.path)}`
  fetch(url, {
    headers: { Authorization: `Bearer ${token}` }
  })
    .then(res => {
      if (!res.ok) throw new Error('File download failed')
      return res.blob()
    })
    .then(blob => {
      const downloadUrl = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = downloadUrl
      a.download = item.name
      document.body.appendChild(a)
      a.click()
      a.remove()
      window.URL.revokeObjectURL(downloadUrl)
      notify(`Downloaded ${item.name}`)
    })
    .catch(err => {
      notify('Download error: ' + err.message, 'error')
    })
}

// Watch props.open to load on open
watch(() => props.open, (newVal) => {
  if (newVal) {
    loadDirectory(currentPath.value)
  }
})
useModalEsc(() => props.open, () => emit('close'))
</script>
