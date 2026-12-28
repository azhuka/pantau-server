import { ref } from 'vue'
import { apiFetch } from './api'
import { isServerOnline } from './formatters'
import { useToast } from './useToast'

export function useWorkspaceConsole({ currentServerId, server, t }) {
  const toast = useToast()

  const isTerminalOpen = ref(false)
  const showTerminalUnlockModal = ref(false)
  const showTerminalCloseModal = ref(false)
  const showTerminalLockModal = ref(false)
  const workspaceTerminalRef = ref(null)
  const userHasTotp = ref(false)
  const terminalLeaseSeconds = ref(0)
  const showFileManagerModal = ref(false)
  const showFileManagerUnlockModal = ref(false)
  const fileManagerLeaseSeconds = ref(0)
  let terminalLeaseTimer = null
  let fileManagerLeaseTimer = null

  function stopLeaseCountdown() {
    if (terminalLeaseTimer) { clearInterval(terminalLeaseTimer); terminalLeaseTimer = null }
  }

  function handleTerminalLeaseExpired() {
    stopLeaseCountdown()
    terminalLeaseSeconds.value = 0
    isTerminalOpen.value = false
    showTerminalCloseModal.value = false
    showTerminalLockModal.value = false
    showTerminalUnlockModal.value = true
    toast.warning('Web Terminal authorization expired. Please re-authorize.')
  }

  function startLeaseCountdown(seconds) {
    stopLeaseCountdown()
    const endsAt = Date.now() + Math.max(0, Number(seconds) || 0) * 1000
    terminalLeaseSeconds.value = Math.max(0, Math.ceil((endsAt - Date.now()) / 1000))
    terminalLeaseTimer = setInterval(() => {
      const rem = Math.ceil((endsAt - Date.now()) / 1000)
      if (rem > 0) terminalLeaseSeconds.value = rem
      else handleTerminalLeaseExpired()
    }, 1000)
  }

  function stopFileManagerLeaseCountdown() {
    if (fileManagerLeaseTimer) { clearInterval(fileManagerLeaseTimer); fileManagerLeaseTimer = null }
  }

  function handleFileManagerLeaseExpired() {
    stopFileManagerLeaseCountdown()
    fileManagerLeaseSeconds.value = 0
    showFileManagerModal.value = false
    showFileManagerUnlockModal.value = true
    toast.warning('File Manager authorization expired. Please re-authorize.')
  }

  function startFileManagerLeaseCountdown(seconds) {
    stopFileManagerLeaseCountdown()
    const endsAt = Date.now() + Math.max(0, Number(seconds) || 0) * 1000
    fileManagerLeaseSeconds.value = Math.max(0, Math.ceil((endsAt - Date.now()) / 1000))
    fileManagerLeaseTimer = setInterval(() => {
      const rem = Math.ceil((endsAt - Date.now()) / 1000)
      if (rem > 0) fileManagerLeaseSeconds.value = rem
      else handleFileManagerLeaseExpired()
    }, 1000)
  }

  async function openTerminalModal() {
    if (!server.value || !currentServerId.value) return
    const targetSid = currentServerId.value
    if (!isServerOnline(server.value)) {
      toast.warning('Host agent is offline or stale: Web Terminal unavailable.')
      return
    }
    if (isTerminalOpen.value) { showTerminalCloseModal.value = true; return }
    try {
      const res = await apiFetch(`/api/servers/${targetSid}/terminal/status`)
      const data = await res.json().catch(() => ({}))
      if (currentServerId.value !== targetSid) return
      if (!res.ok) { toast.error(data.detail || 'Failed to check terminal status'); return }
      if (!data.allow_web_terminal) { toast.warning(t('term_disabled_msg') || 'Web Terminal is disabled for this asset.'); return }
      if (!data.can_terminal) { toast.error(t('term_no_permission_msg') || 'Access denied: Web Terminal permission is required.'); return }
      userHasTotp.value = Boolean(data.user_has_totp)
      if (data.is_unlocked && data.remaining_seconds > 0) {
        isTerminalOpen.value = true; startLeaseCountdown(data.remaining_seconds)
      } else {
        showTerminalUnlockModal.value = true
      }
    } catch (err) {
      if (currentServerId.value === targetSid) {
        toast.error('Failed to initialize terminal session: ' + (err.message || 'Error'))
      }
    }
  }

  function openTerminalFromFileManager() {
    if (isTerminalOpen.value) return
    openTerminalModal()
  }

  function onTerminalUnlocked(payload) {
    isTerminalOpen.value = true
    startLeaseCountdown(payload?.remaining_seconds || 900)
  }

  function confirmCloseTerminal() {
    showTerminalCloseModal.value = false
    isTerminalOpen.value = false
  }

  async function confirmLockTerminal() {
    showTerminalLockModal.value = false
    try {
      const res = await apiFetch(`/api/servers/${currentServerId.value}/terminal/lock`, {
        method: 'POST',
      })
      if (!res.ok) {
        const data = await res.json().catch(() => ({}))
        toast.error(data.detail || `Failed to lock terminal session (HTTP ${res.status})`)
        return
      }
    } catch (err) {
      console.error('Failed to lock terminal:', err)
      toast.error(`Failed to lock terminal session: ${err?.message || 'Network error'}`)
      return
    }
    isTerminalOpen.value = false
    stopLeaseCountdown()
  }

  async function openFileManagerModal() {
    if (!server.value || !currentServerId.value) return
    const targetSid = currentServerId.value
    if (!isServerOnline(server.value)) {
      toast.warning('Host agent is offline or stale: File Manager unavailable.')
      return
    }
    try {
      const res = await apiFetch(`/api/servers/${targetSid}/files/status`)
      const data = await res.json().catch(() => ({}))
      if (currentServerId.value !== targetSid) return
      if (!res.ok) { toast.error(data.detail || 'Failed to check File Manager status'); return }
      if (!data.can_file_manager) { toast.error('Access denied: File Manager permission (can_file_manager) is required.'); return }
      userHasTotp.value = Boolean(data.user_has_totp)
      if (data.is_unlocked && data.remaining_seconds > 0) {
        showFileManagerModal.value = true
        startFileManagerLeaseCountdown(data.remaining_seconds)
      } else {
        showFileManagerUnlockModal.value = true
      }
    } catch (err) {
      if (currentServerId.value === targetSid) {
        toast.error('Failed to initialize File Manager: ' + (err.message || 'Error'))
      }
    }
  }

  function onFileManagerUnlocked(payload) {
    showFileManagerModal.value = true
    startFileManagerLeaseCountdown(payload?.remaining_seconds || 900)
  }

  function onFileManagerClosed() {
    showFileManagerModal.value = false
    stopFileManagerLeaseCountdown()
  }

  return {
    isTerminalOpen, showTerminalUnlockModal, showTerminalCloseModal, showTerminalLockModal,
    workspaceTerminalRef, userHasTotp, terminalLeaseSeconds, showFileManagerModal, showFileManagerUnlockModal,
    fileManagerLeaseSeconds,
    startLeaseCountdown, stopLeaseCountdown, openTerminalModal, openTerminalFromFileManager, onTerminalUnlocked, handleTerminalLeaseExpired,
    confirmCloseTerminal, confirmLockTerminal, openFileManagerModal, onFileManagerUnlocked,
    handleFileManagerLeaseExpired, onFileManagerClosed, stopFileManagerLeaseCountdown
  }
}
