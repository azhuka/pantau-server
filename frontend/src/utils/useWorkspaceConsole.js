import { ref } from 'vue'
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
  let terminalLeaseTimer = null

  function stopLeaseCountdown() {
    if (terminalLeaseTimer) { clearInterval(terminalLeaseTimer); terminalLeaseTimer = null }
  }

  function startLeaseCountdown(seconds) {
    stopLeaseCountdown()
    terminalLeaseSeconds.value = seconds
    terminalLeaseTimer = setInterval(() => {
      if (terminalLeaseSeconds.value > 0) terminalLeaseSeconds.value -= 1
      else { stopLeaseCountdown(); isTerminalOpen.value = false }
    }, 1000)
  }

  async function openTerminalModal() {
    if (!server.value || !currentServerId.value) return
    if (isTerminalOpen.value) { showTerminalCloseModal.value = true; return }
    try {
      const token = localStorage.getItem('pantau_token') || ''
      const res = await fetch(`/api/servers/${currentServerId.value}/terminal/status`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) { toast.error(data.detail || 'Failed to check terminal status'); return }
      if (!data.allow_web_terminal) { toast.warning(t('term_disabled_msg') || 'Web Terminal is disabled for this asset.'); return }
      if (!data.can_terminal) { toast.error(t('term_no_permission_msg') || 'Access denied: Web Terminal permission is required.'); return }
      if (data.is_unlocked && data.remaining_seconds > 0) {
        isTerminalOpen.value = true; startLeaseCountdown(data.remaining_seconds)
      } else {
        userHasTotp.value = Boolean(data.user_has_totp); showTerminalUnlockModal.value = true
      }
    } catch (err) {
      toast.error('Failed to initialize terminal session: ' + (err.message || 'Error'))
    }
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
      const token = localStorage.getItem('pantau_token') || ''
      await fetch(`/api/servers/${currentServerId.value}/terminal/lock`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) }
      })
    } catch (err) {
      console.error('Failed to lock terminal:', err)
    }
    isTerminalOpen.value = false
    stopLeaseCountdown()
  }

  async function openFileManagerModal() {
    if (!server.value || !currentServerId.value) return
    try {
      const token = localStorage.getItem('pantau_token') || ''
      const res = await fetch(`/api/servers/${currentServerId.value}/files/status`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) { toast.error(data.detail || 'Failed to check File Manager status'); return }
      if (!data.can_file_manager) { toast.error('Access denied: File Manager permission (can_file_manager) is required.'); return }
      if (data.is_unlocked && data.remaining_seconds > 0) showFileManagerModal.value = true
      else { userHasTotp.value = Boolean(data.user_has_totp); showFileManagerUnlockModal.value = true }
    } catch (err) {
      toast.error('Failed to initialize File Manager: ' + (err.message || 'Error'))
    }
  }

  return {
    isTerminalOpen, showTerminalUnlockModal, showTerminalCloseModal, showTerminalLockModal,
    workspaceTerminalRef, userHasTotp, terminalLeaseSeconds, showFileManagerModal, showFileManagerUnlockModal,
    startLeaseCountdown, stopLeaseCountdown, openTerminalModal, onTerminalUnlocked,
    confirmCloseTerminal, confirmLockTerminal, openFileManagerModal
  }
}
