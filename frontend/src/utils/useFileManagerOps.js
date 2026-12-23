import { ref, computed } from 'vue'
import { apiFetch } from './api'
import { confirmAction } from './useToast'

/**
 * Manages remote file manager CRUD, clipboard, permissions, upload, download, and text editor actions.
 */
export function useFileManagerOps({ props, currentPath, selectedPaths, notify, loadDirectory, onLeaseExpired }) {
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
  const chownOwner = ref('operator')
  const chownGroup = ref('')
  const itemToDelete = ref(null)
  const editingFile = ref(null)
  const editorContent = ref('')
  const savingFile = ref(false)
  const clipboard = ref(null)
  const itemToDuplicate = ref(null)
  const duplicateNewName = ref('')
  const showUploadDialog = ref(false)
  const selectedUploadFile = ref(null)
  const uploading = ref(false)

  const editorLineCount = computed(() => (editorContent.value.match(/\n/g) || []).length + 1)

  async function postJson(subpath, payload) {
    const res = await apiFetch(`/api/servers/${props.server.id}/files/${subpath}`, {
      method: 'POST',
      body: JSON.stringify(payload)
    })
    if (res.status === 423) {
      if (onLeaseExpired) onLeaseExpired()
      return { ok: false, leaseExpired: true, data: {} }
    }
    const data = await res.json().catch(() => ({}))
    return { ok: res.ok && data.ok, leaseExpired: false, data }
  }

  function copyItem(item) {
    clipboard.value = { mode: 'copy', items: [item.path], sourceDir: currentPath.value }
    notify(`Copied to clipboard: ${item.name}`)
  }

  function cutItem(item) {
    clipboard.value = { mode: 'cut', items: [item.path], sourceDir: currentPath.value }
    notify(`Cut to clipboard: ${item.name}`)
  }

  const isCut = (path) => clipboard.value?.mode === 'cut' && clipboard.value?.items?.includes(path)
  const clearClipboard = () => { clipboard.value = null }

  async function pasteClipboard() {
    if (!clipboard.value?.items?.length) return
    const isCutMode = clipboard.value.mode === 'cut'
    try {
      const { ok, leaseExpired, data } = await postJson(isCutMode ? 'move' : 'copy', {
        sources: clipboard.value.items,
        destination: currentPath.value
      })
      if (leaseExpired) return
      if (ok) {
        notify(`Pasted ${clipboard.value.items.length} item(s) successfully`)
        if (isCutMode) clipboard.value = null
        await loadDirectory(currentPath.value, false)
      } else {
        notify(data.detail || 'Failed to paste items', 'error')
      }
    } catch (err) {
      notify('Error pasting items: ' + err.message, 'error')
    }
  }

  function openDuplicateModal(item) {
    itemToDuplicate.value = item
    const now = new Date()
    const pad = n => String(n).padStart(2, '0')
    const ts = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}`
    if (!item.is_dir && item.name.includes('.') && !item.name.startsWith('.')) {
      const idx = item.name.lastIndexOf('.')
      duplicateNewName.value = `${item.name.substring(0, idx)}_${ts}${item.name.substring(idx)}`
    } else {
      duplicateNewName.value = `${item.name}_${ts}`
    }
  }

  async function submitDuplicate() {
    const targetName = duplicateNewName.value.trim()
    if (!itemToDuplicate.value || !targetName) return
    try {
      const { ok, leaseExpired, data } = await postJson('duplicate', { source: itemToDuplicate.value.path, target_name: targetName })
      if (leaseExpired) return
      if (ok) {
        notify(`Duplicated to ${targetName}`)
        itemToDuplicate.value = null
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to duplicate item', 'error')
    } catch (err) {
      notify('Error duplicating: ' + err.message, 'error')
    }
  }

  function openUploadModal() {
    selectedUploadFile.value = null
    showUploadDialog.value = true
  }

  function onFileSelected(e) {
    const files = e.target.files
    if (files?.length) selectedUploadFile.value = files[0]
  }

  async function submitUpload() {
    if (!selectedUploadFile.value || uploading.value) return
    uploading.value = true
    const formData = new FormData()
    formData.append('destination', currentPath.value)
    formData.append('file', selectedUploadFile.value)
    try {
      const res = await apiFetch(`/api/servers/${props.server.id}/files/upload`, {
        method: 'POST',
        body: formData
      })
      if (res.status === 423 && onLeaseExpired) { onLeaseExpired(); return }
      const data = await res.json()
      if (data.ok) {
        notify(`Uploaded ${selectedUploadFile.value.name} successfully`)
        showUploadDialog.value = false
        selectedUploadFile.value = null
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to upload file', 'error')
    } catch (err) {
      notify('Error uploading file: ' + err.message, 'error')
    } finally {
      uploading.value = false
    }
  }

  const dirPrefix = () => (currentPath.value.endsWith('/') ? currentPath.value : currentPath.value + '/')

  async function submitNewFile() {
    const name = newFileName.value.trim()
    if (!name) return
    const newPath = dirPrefix() + name
    try {
      const { ok, leaseExpired, data } = await postJson('touch', { path: newPath })
      if (leaseExpired) return
      if (ok) {
        showNewFileDialog.value = false
        newFileName.value = ''
        notify(`File ${name} created`)
        await loadDirectory(currentPath.value, false)
        openEditor({ name, path: newPath, is_dir: false })
      } else notify(data.detail || 'Failed to create file', 'error')
    } catch (err) {
      notify('Error creating file: ' + err.message, 'error')
    }
  }

  async function submitNewDir() {
    const name = newDirName.value.trim()
    if (!name) return
    try {
      const { ok, leaseExpired, data } = await postJson('mkdir', { path: dirPrefix() + name })
      if (leaseExpired) return
      if (ok) {
        showNewDirDialog.value = false
        newDirName.value = ''
        notify(`Folder ${name} created`)
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to create folder', 'error')
    } catch (err) {
      notify('Error creating folder: ' + err.message, 'error')
    }
  }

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
    try {
      const { ok, leaseExpired, data } = await postJson('rename', { old_path: itemToRename.value.path, new_path: dirPrefix() + newName })
      if (leaseExpired) return
      if (ok) {
        notify(`Renamed to ${newName}`)
        itemToRename.value = null
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to rename', 'error')
    } catch (err) {
      notify('Error renaming: ' + err.message, 'error')
    }
  }

  function openChmodModal(item) {
    isBatchChmod.value = false
    itemToChmod.value = item
    chmodOctalMode.value = item.is_dir ? '0755' : '0644'
  }

  function openBatchChmodModal() {
    if (!selectedPaths.value.length) return
    isBatchChmod.value = true
    itemToChmod.value = { name: `${selectedPaths.value.length} selected items`, path: `${selectedPaths.value.length} selected items` }
    chmodOctalMode.value = '0644'
  }

  async function submitChmod() {
    const mode = chmodOctalMode.value.trim()
    if (!itemToChmod.value || !mode) return
    try {
      const { ok, leaseExpired, data } = await postJson(
        isBatchChmod.value ? 'batch-chmod' : 'chmod',
        isBatchChmod.value ? { paths: selectedPaths.value, mode } : { path: itemToChmod.value.path, mode }
      )
      if (leaseExpired) return
      if (ok) {
        notify(`Permissions updated to ${mode}`)
        itemToChmod.value = null
        isBatchChmod.value = false
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to update permissions', 'error')
    } catch (err) {
      notify('Error updating permissions: ' + err.message, 'error')
    }
  }

  function openChownModal(item) {
    itemToChown.value = item
    chownOwner.value = item.owner || 'operator'
    chownGroup.value = item.group || ''
  }

  async function submitChown() {
    const owner = chownOwner.value.trim()
    const group = chownGroup.value.trim()
    if (!itemToChown.value || !owner) return
    try {
      const { ok, leaseExpired, data } = await postJson('chown', { path: itemToChown.value.path, owner, group: group || null })
      if (leaseExpired) return
      if (ok) {
        notify(`Ownership updated to ${group ? `${owner}:${group}` : owner}`)
        itemToChown.value = null
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to update ownership', 'error')
    } catch (err) {
      notify('Error updating ownership: ' + err.message, 'error')
    }
  }

  const confirmDeleteItem = (item) => { itemToDelete.value = item }

  async function executeDeleteItem() {
    if (!itemToDelete.value) return
    try {
      const { ok, leaseExpired, data } = await postJson('rm', { path: itemToDelete.value.path })
      if (leaseExpired) return
      if (ok) {
        notify(`Deleted: ${itemToDelete.value.name}`)
        itemToDelete.value = null
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to delete item', 'error')
    } catch (err) {
      notify('Error deleting item: ' + err.message, 'error')
    }
  }

  async function confirmBulkDelete() {
    const targets = [...selectedPaths.value]
    const count = targets.length
    if (!count) return
    const confirmed = await confirmAction({
      title: 'Delete Selected Items',
      message: `Are you sure you want to delete ${count} selected items?`,
      confirmText: 'Delete',
      variant: 'danger',
    })
    if (!confirmed) return
    try {
      const { ok, leaseExpired, data } = await postJson('batch-rm', { paths: targets })
      if (leaseExpired) return
      if (ok) {
        notify(`Deleted ${data.count ?? count} items`)
        selectedPaths.value = []
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to delete selected items', 'error')
    } catch (err) {
      notify('Error deleting selected items: ' + err.message, 'error')
    }
  }

  async function openEditor(item) {
    try {
      const res = await apiFetch(`/api/servers/${props.server.id}/files/content?path=${encodeURIComponent(item.path)}`)
      if (res.status === 423 && onLeaseExpired) { onLeaseExpired(); return }
      const data = await res.json()
      if (data.ok) {
        editingFile.value = item
        editorContent.value = data.content
      } else notify(data.detail || 'Unable to open file in editor', 'error')
    } catch (err) {
      notify('Error reading file: ' + err.message, 'error')
    }
  }

  async function saveEditor() {
    if (!editingFile.value || savingFile.value) return
    savingFile.value = true
    try {
      const { ok, leaseExpired, data } = await postJson('save', { path: editingFile.value.path, content: editorContent.value, make_backup: true })
      if (leaseExpired) return
      if (ok) {
        notify(`Saved ${editingFile.value.name}` + (data.backup_created ? ' (.bak created)' : ''))
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to save file', 'error')
    } catch (err) {
      notify('Error saving file: ' + err.message, 'error')
    } finally {
      savingFile.value = false
    }
  }

  const closeEditor = () => { editingFile.value = null }

  function downloadFile(item) {
    apiFetch(`/api/servers/${props.server.id}/files/download?path=${encodeURIComponent(item.path)}`)
      .then(res => {
        if (res.status === 423) {
          if (onLeaseExpired) onLeaseExpired()
          return null
        }
        if (!res.ok) throw new Error('File download failed')
        return res.blob()
      })
      .then(blob => {
        if (!blob) return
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
      .catch(err => notify('Download error: ' + err.message, 'error'))
  }

  return {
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
  }
}
