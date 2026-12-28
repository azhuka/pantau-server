import { onMounted, onUnmounted, watch } from 'vue'
import { isServerOnline } from './formatters'

/**
 * Manages host switching, keyboard navigation (Esc / [ / ]), and maintenance updates in ServerWorkspaceModal.
 */
export function useWorkspaceModalNav({
  props, emit, currentServerId, showHostDropdown, allAssets,
  isTerminalOpen, workspaceTerminalRef, stopLeaseCountdown, stopFileManagerLeaseCountdown, stopAptBgPoll,
  refreshData, server, guardrailAction, showGuardrailModal,
  modalRefs, showFileManagerModal, subTabs, activeSubTab,
  openTerminalModal, openFileManagerModal, showMaintenanceModal,
}) {
  watch(subTabs, (available) => {
    if (!available.some(tb => tb.id === activeSubTab.value)) activeSubTab.value = 'overview'
  })
  watch(() => props.serverId, (newId) => {
    if (newId && newId !== currentServerId.value) currentServerId.value = newId
  })
  watch(currentServerId, (newId) => {
    if (newId) refreshData()
  })
  watch(() => props.initialFloatingTool, (tool) => {
    if (tool === 'terminal') openTerminalModal()
    else if (tool === 'files') openFileManagerModal()
    else if (tool === 'maintenance') showMaintenanceModal.value = true
    else if (tool === 'ssh') activeSubTab.value = 'accounts'
    else if (tool === 'storage') activeSubTab.value = 'overview'
    else if (tool && ['overview', 'problems', 'services', 'ports', 'processes', 'firewall', 'accounts', 'cron', 'fim', 'packages', 'ssl', 'logs', 'settings'].includes(tool)) {
      activeSubTab.value = tool
    }
  }, { immediate: true })
  function handleClose() {
    if (isTerminalOpen.value) {
      modalRefs.showTerminalCloseModal.value = true
      return
    }
    emit('close')
  }

  function selectHost(sid) {
    showHostDropdown.value = false
    showFileManagerModal.value = false
    if (isTerminalOpen.value) workspaceTerminalRef.value?.closeSession()
    currentServerId.value = sid
    isTerminalOpen.value = false
    stopLeaseCountdown()
    stopFileManagerLeaseCountdown?.()
    stopAptBgPoll()
    emit('switch-server', sid)
  }

  function navigateHost(dir) {
    if (!allAssets.value?.length) return
    const idx = allAssets.value.findIndex((s) => s.id === currentServerId.value)
    if (idx === -1) return
    const next = allAssets.value[(idx + dir + allAssets.value.length) % allAssets.value.length]
    if (next) selectHost(next.id)
  }

  function openGuardrailConfirm(action) {
    if (isServerOnline(server.value)) {
      guardrailAction.value = action
      showGuardrailModal.value = true
    }
  }

  function onMaintenanceUpdated(data) {
    if (!server.value) return
    server.value.is_maintenance = data.is_maintenance ? 1 : 0
    server.value.maintenance_until = data.maintenance_until
    server.value.maintenance_reason = data.maintenance_reason
    emit('server-updated', server.value)
  }

  function handleKeyDown(e) {
    if (!props.isOpen || props.isMinimized) return
    if (e.key === 'Escape') {
      if (showHostDropdown.value) { showHostDropdown.value = false; return }
      for (const m of Object.values(modalRefs)) {
        if (m.value) { m.value = false; return }
      }
      if (!showFileManagerModal.value) handleClose()
      return
    }
    const tag = (e.target?.tagName || '').toUpperCase()
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag) || e.target?.isContentEditable || e.target?.closest?.('.xterm')) return
    if (e.key === '[') navigateHost(-1)
    else if (e.key === ']') navigateHost(1)
  }

  let wsPollTimer = null

  onMounted(() => {
    window.addEventListener('keydown', handleKeyDown)
    if (props.serverId) refreshData()
    wsPollTimer = setInterval(() => {
      if (!props.isOpen || props.isMinimized || !currentServerId.value) return
      if (typeof document !== 'undefined' && document.hidden) return
      refreshData({ silent: true })
    }, 10000)
  })

  onUnmounted(() => {
    window.removeEventListener('keydown', handleKeyDown)
    if (wsPollTimer) { clearInterval(wsPollTimer); wsPollTimer = null }
    stopLeaseCountdown()
    stopFileManagerLeaseCountdown?.()
    stopAptBgPoll()
  })

  return { handleClose, selectHost, navigateHost, openGuardrailConfirm, onMaintenanceUpdated }
}
