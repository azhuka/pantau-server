import { ref, computed, type Ref } from 'vue'
import { apiFetch } from './api'
import { confirmAction } from './useToast'

export interface RemoteFileItem {
  name: string
  path: string
  is_dir: boolean
  owner?: string
  group?: string
  size?: number
  mode?: string
}

export interface FileClipboardState {
  mode: 'copy' | 'cut'
  items: string[]
  sourceDir: string
}

export type NotifyFn = (message: string, type?: 'success' | 'error' | 'info' | 'warning') => void

export interface UseFileManagerOpsParams {
  props: { server: { id: number } }
  currentPath: Ref<string>
  selectedPaths: Ref<string[]>
  notify: NotifyFn
  loadDirectory: (path: string, resetSelection?: boolean) => Promise<void>
  onLeaseExpired?: (() => void) | null
}

interface ApiJsonResponse {
  ok?: boolean
  detail?: string
  count?: number
  content?: string
  backup_created?: boolean
}

function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err)
}

/**
 * Manages remote file manager CRUD, clipboard, permissions, upload, download, and text editor actions.
 */
export function useFileManagerOps({ props, currentPath, selectedPaths, notify, loadDirectory, onLeaseExpired }: UseFileManagerOpsParams) {
  const showNewFileDialog = ref(false)
  const newFileName = ref('')
  const showNewDirDialog = ref(false)
  const newDirName = ref('')
  const itemToRename: Ref<RemoteFileItem | null> = ref(null)
  const renameNewName = ref('')
  const itemToChmod: Ref<Pick<RemoteFileItem, 'name' | 'path'> & { is_dir?: boolean } | null> = ref(null)
  const isBatchChmod = ref(false)
  const chmodOctalMode = ref('0644')
  const itemToChown: Ref<RemoteFileItem | null> = ref(null)
  const chownOwner = ref('operator')
  const chownGroup = ref('')
  const itemToDelete: Ref<RemoteFileItem | null> = ref(null)
  const editingFile: Ref<RemoteFileItem | null> = ref(null)
  const editorContent = ref('')
  const savingFile = ref(false)
  const clipboard: Ref<FileClipboardState | null> = ref(null)
  const itemToDuplicate: Ref<RemoteFileItem | null> = ref(null)
  const duplicateNewName = ref('')
  const showUploadDialog = ref(false)
  const selectedUploadFile: Ref<File | null> = ref(null)
  const uploading = ref(false)

  const editorLineCount = computed(() => (editorContent.value.match(/\n/g) || []).length + 1)

  async function postJson(subpath: string, payload: Record<string, unknown>): Promise<{ ok: boolean; leaseExpired: boolean; data: ApiJsonResponse }> {
    const res = await apiFetch(`/api/servers/${props.server.id}/files/${subpath}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    })
    if (res.status === 423) {
      if (onLeaseExpired) onLeaseExpired()
      return { ok: false, leaseExpired: true, data: {} }
    }
    const data = (await res.json().catch(() => ({}))) as ApiJsonResponse
    return { ok: Boolean(res.ok && data.ok), leaseExpired: false, data }
  }

  function copyItem(item: RemoteFileItem): void {
    clipboard.value = { mode: 'copy', items: [item.path], sourceDir: currentPath.value }
    notify(`Copied to clipboard: ${item.name}`)
  }

  function cutItem(item: RemoteFileItem): void {
    clipboard.value = { mode: 'cut', items: [item.path], sourceDir: currentPath.value }
    notify(`Cut to clipboard: ${item.name}`)
  }

  const isCut = (path: string): boolean => Boolean(clipboard.value?.mode === 'cut' && clipboard.value.items.includes(path))
  const clearClipboard = (): void => { clipboard.value = null }

  async function pasteClipboard(): Promise<void> {
    if (!clipboard.value?.items?.length) return
    const isCutMode = clipboard.value.mode === 'cut'
    try {
      const { ok, leaseExpired, data } = await postJson(isCutMode ? 'move' : 'copy', {
        sources: clipboard.value.items,
        destination: currentPath.value,
      })
      if (leaseExpired) return
      if (ok) {
        notify(`Pasted ${clipboard.value.items.length} item(s) successfully`)
        if (isCutMode) clipboard.value = null
        await loadDirectory(currentPath.value, false)
      } else {
        notify(data.detail || 'Failed to paste items', 'error')
      }
    } catch (err: unknown) {
      notify('Error pasting items: ' + errorMessage(err), 'error')
    }
  }

  function openDuplicateModal(item: RemoteFileItem): void {
    itemToDuplicate.value = item
    const now = new Date()
    const pad = (n: number) => String(n).padStart(2, '0')
    const ts = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}`
    if (!item.is_dir && item.name.includes('.') && !item.name.startsWith('.')) {
      const idx = item.name.lastIndexOf('.')
      duplicateNewName.value = `${item.name.substring(0, idx)}_${ts}${item.name.substring(idx)}`
    } else {
      duplicateNewName.value = `${item.name}_${ts}`
    }
  }

  async function submitDuplicate(): Promise<void> {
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
    } catch (err: unknown) {
      notify('Error duplicating: ' + errorMessage(err), 'error')
    }
  }

  function openUploadModal(): void {
    selectedUploadFile.value = null
    showUploadDialog.value = true
  }

  function onFileSelected(e: Event): void {
    const target = e.target as HTMLInputElement | null
    const files = target?.files
    if (files?.length) selectedUploadFile.value = files[0]
  }

  async function submitUpload(): Promise<void> {
    if (!selectedUploadFile.value || uploading.value) return
    uploading.value = true
    const formData = new FormData()
    formData.append('destination', currentPath.value)
    formData.append('file', selectedUploadFile.value)
    try {
      const res = await apiFetch(`/api/servers/${props.server.id}/files/upload`, {
        method: 'POST',
        body: formData,
      })
      if (res.status === 423 && onLeaseExpired) { onLeaseExpired(); return }
      const data = (await res.json()) as ApiJsonResponse
      if (data.ok) {
        notify(`Uploaded ${selectedUploadFile.value.name} successfully`)
        showUploadDialog.value = false
        selectedUploadFile.value = null
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to upload file', 'error')
    } catch (err: unknown) {
      notify('Error uploading file: ' + errorMessage(err), 'error')
    } finally {
      uploading.value = false
    }
  }

  const dirPrefix = (): string => (currentPath.value.endsWith('/') ? currentPath.value : currentPath.value + '/')

  async function submitNewFile(): Promise<void> {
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
        await openEditor({ name, path: newPath, is_dir: false })
      } else notify(data.detail || 'Failed to create file', 'error')
    } catch (err: unknown) {
      notify('Error creating file: ' + errorMessage(err), 'error')
    }
  }

  async function submitNewDir(): Promise<void> {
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
    } catch (err: unknown) {
      notify('Error creating folder: ' + errorMessage(err), 'error')
    }
  }

  function openRenameModal(item: RemoteFileItem): void {
    itemToRename.value = item
    renameNewName.value = item.name
  }

  async function submitRename(): Promise<void> {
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
    } catch (err: unknown) {
      notify('Error renaming: ' + errorMessage(err), 'error')
    }
  }

  function openChmodModal(item: RemoteFileItem): void {
    isBatchChmod.value = false
    itemToChmod.value = item
    chmodOctalMode.value = item.is_dir ? '0755' : '0644'
  }

  function openBatchChmodModal(): void {
    if (!selectedPaths.value.length) return
    isBatchChmod.value = true
    itemToChmod.value = { name: `${selectedPaths.value.length} selected items`, path: `${selectedPaths.value.length} selected items` }
    chmodOctalMode.value = '0644'
  }

  async function submitChmod(): Promise<void> {
    const mode = chmodOctalMode.value.trim()
    if (!itemToChmod.value || !mode) return
    try {
      const { ok, leaseExpired, data } = await postJson(
        isBatchChmod.value ? 'batch-chmod' : 'chmod',
        isBatchChmod.value ? { paths: selectedPaths.value, mode } : { path: itemToChmod.value.path, mode },
      )
      if (leaseExpired) return
      if (ok) {
        notify(`Permissions updated to ${mode}`)
        itemToChmod.value = null
        isBatchChmod.value = false
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to update permissions', 'error')
    } catch (err: unknown) {
      notify('Error updating permissions: ' + errorMessage(err), 'error')
    }
  }

  function openChownModal(item: RemoteFileItem): void {
    itemToChown.value = item
    chownOwner.value = item.owner || 'operator'
    chownGroup.value = item.group || ''
  }

  async function submitChown(): Promise<void> {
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
    } catch (err: unknown) {
      notify('Error updating ownership: ' + errorMessage(err), 'error')
    }
  }

  const confirmDeleteItem = (item: RemoteFileItem): void => { itemToDelete.value = item }

  async function executeDeleteItem(): Promise<void> {
    if (!itemToDelete.value) return
    try {
      const { ok, leaseExpired, data } = await postJson('rm', { path: itemToDelete.value.path })
      if (leaseExpired) return
      if (ok) {
        notify(`Deleted: ${itemToDelete.value.name}`)
        itemToDelete.value = null
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to delete item', 'error')
    } catch (err: unknown) {
      notify('Error deleting item: ' + errorMessage(err), 'error')
    }
  }

  async function confirmBulkDelete(): Promise<void> {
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
    } catch (err: unknown) {
      notify('Error deleting selected items: ' + errorMessage(err), 'error')
    }
  }

  async function openEditor(item: RemoteFileItem): Promise<void> {
    try {
      const res = await apiFetch(`/api/servers/${props.server.id}/files/content?path=${encodeURIComponent(item.path)}`)
      if (res.status === 423 && onLeaseExpired) { onLeaseExpired(); return }
      const data = (await res.json()) as ApiJsonResponse
      if (data.ok) {
        editingFile.value = item
        editorContent.value = data.content ?? ''
      } else notify(data.detail || 'Unable to open file in editor', 'error')
    } catch (err: unknown) {
      notify('Error reading file: ' + errorMessage(err), 'error')
    }
  }

  async function saveEditor(): Promise<void> {
    if (!editingFile.value || savingFile.value) return
    savingFile.value = true
    try {
      const { ok, leaseExpired, data } = await postJson('save', { path: editingFile.value.path, content: editorContent.value, make_backup: true })
      if (leaseExpired) return
      if (ok) {
        notify(`Saved ${editingFile.value.name}` + (data.backup_created ? ' (.bak created)' : ''))
        await loadDirectory(currentPath.value, false)
      } else notify(data.detail || 'Failed to save file', 'error')
    } catch (err: unknown) {
      notify('Error saving file: ' + errorMessage(err), 'error')
    } finally {
      savingFile.value = false
    }
  }

  const closeEditor = (): void => { editingFile.value = null }

  function downloadFile(item: RemoteFileItem): void {
    apiFetch(`/api/servers/${props.server.id}/files/download?path=${encodeURIComponent(item.path)}`)
      .then((res) => {
        if (res.status === 423) {
          if (onLeaseExpired) onLeaseExpired()
          return null
        }
        if (!res.ok) throw new Error('File download failed')
        return res.blob()
      })
      .then((blob) => {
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
      .catch((err: unknown) => notify('Download error: ' + errorMessage(err), 'error'))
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
