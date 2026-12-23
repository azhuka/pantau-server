import { onBeforeUnmount } from 'vue'
import { apiFetch, getAuthHeaders } from './api'
import { useToast, confirmAction } from './useToast'

export function useWorkspaceActions({ props, currentServerId, actionBusy, loadServerData, emit, t }) {
  const toast = useToast()
  const authHeaders = (json = false) => getAuthHeaders(json ? { 'Content-Type': 'application/json' } : {})
  const refreshTimers = new Set()

  function scheduleRefresh(delayMs, targetSid, clearBusy = false) {
    const id = setTimeout(() => {
      refreshTimers.delete(id)
      if (props.isOpen && currentServerId.value === targetSid) {
        loadServerData()
        emit('refresh-problems')
      }
      if (clearBusy && currentServerId.value === targetSid) {
        actionBusy.value = false
      }
    }, delayMs)
    refreshTimers.add(id)
  }

  onBeforeUnmount(() => {
    for (const id of refreshTimers) clearTimeout(id)
    refreshTimers.clear()
  })

  async function dispatchAction(action, params) {
    const targetSid = currentServerId.value
    actionBusy.value = true
    try {
      const res = await apiFetch(`/api/servers/${targetSid}/actions`, {
        method: 'POST',
        headers: authHeaders(true),
        body: JSON.stringify({ action, params }),
      })
      const data = await res.json()
      if (data.ok) {
        toast.success(data.message)
        if (currentServerId.value === targetSid) loadServerData()
        scheduleRefresh(2200, targetSid, true)
        // Follow-up refreshes for async agent commands (e.g., fim_rebaseline) that report on the next heartbeat
        for (const delay of [6500, 12000]) {
          scheduleRefresh(delay, targetSid, false)
        }
      } else {
        actionBusy.value = false
        toast.error(t('msg_failed') + (data.detail || 'Error'))
      }
    } catch (err) {
      actionBusy.value = false
      toast.error(t('msg_conn_failed') + err.message)
    }
  }

  async function postServerApi(path, body, fallbackErr) {
    try {
      const res = await apiFetch(`/api/servers/${currentServerId.value}${path}`, {
        method: 'POST',
        headers: authHeaders(Boolean(body)),
        ...(body ? { body: JSON.stringify(body) } : {}),
      })
      const data = await res.json()
      if (res.ok && data.ok) { toast.success(data.message); loadServerData() }
      else toast.error(data.detail || fallbackErr)
    } catch (err) {
      toast.error(t('msg_conn_failed') + err.message)
    }
  }

  async function restartService(unitName) {
    const ok = await confirmAction({ title: 'Restart Service', message: t('confirm_restart_service', { unit: unitName }), confirmText: 'Restart', variant: 'warning' })
    if (ok) await dispatchAction('restart_service', { name: unitName, unit: unitName })
  }

  async function handleServiceAction({ action, unit }) {
    if (action === 'restart_service') return restartService(unit)
    const verbMap = { start_service: 'Start', stop_service: 'Stop', reload_service: 'Reload', enable_service: 'Enable Autostart', disable_service: 'Disable Autostart' }
    const verb = verbMap[action] || 'Execute'
    const ok = await confirmAction({ title: `${verb} Service`, message: `${verb} systemd service '${unit}' on target host?`, confirmText: verb, variant: action === 'stop_service' || action === 'disable_service' ? 'danger' : 'warning' })
    if (ok) await dispatchAction(action, { name: unit, unit })
  }

  function handleMonitoredUpdated({ ok, message }) {
    if (ok) { toast.success(message || 'Monitored services updated'); loadServerData() }
    else toast.error(message || 'Failed to update monitored services')
  }

  const handleMonitorPort = ({ service_name, port, process_name }) =>
    postServerApi('/services/add', { service_name, port, process_name, is_core: true }, 'Failed to monitor port as service')

  async function handleFirewallPort({ port, rule }) {
    const isDeny = rule === 'deny'
    const ok = await confirmAction({ title: isDeny ? 'Block Port (Firewall)' : 'Allow Port (Firewall)', message: `${isDeny ? 'Block' : 'Allow'} traffic on port '${port}' via host firewall?`, confirmText: isDeny ? 'Block Port' : 'Allow Port', variant: isDeny ? 'danger' : 'warning' })
    if (ok) await dispatchAction('firewall_port_rule', { port, rule })
  }

  const handleGenericAction = ({ action, params }) => dispatchAction(action, params)
  const handleFimAck = (eventId) => postServerApi(`/fim/${eventId}/ack`, null, 'Failed to acknowledge FIM event')
  const handleFimUnack = (eventId) => postServerApi(`/fim/${eventId}/unack`, null, 'Failed to revert FIM acknowledgment')
  const handleFimAckAll = () => postServerApi('/fim/ack-all', null, 'Failed to acknowledge FIM events')

  async function handleUserAction({ action, params }) {
    const uname = params?.username || ''
    if (action === 'user_create') return dispatchAction('user_create', params)
    const verbMap = { user_lock: 'Lock Account', user_unlock: 'Unlock Account', user_delete: 'Delete Account' }
    const ok = await confirmAction({ title: verbMap[action] || 'User Action', message: action === 'user_delete' ? `Delete Linux user '${uname}' from target host?` : `${verbMap[action] || action} for '${uname}'?`, confirmText: verbMap[action] || 'Confirm', variant: action === 'user_delete' ? 'danger' : 'warning' })
    if (ok) await dispatchAction(action, params)
  }

  async function killProcess(payload) {
    const pid = typeof payload === 'object' ? payload.pid : payload
    const signal = typeof payload === 'object' && payload.signal ? payload.signal : 'SIGTERM'
    const pname = typeof payload === 'object' ? payload.pname : ''
    const isKill = signal === 'SIGKILL'
    const ok = await confirmAction({ title: 'Process Signal Confirmation', message: isKill ? `Force terminate (SIGKILL) process PID ${pid} (${pname || 'process'})?` : `Send ${signal} to process PID ${pid} (${pname || 'process'})?`, confirmText: `Send ${signal}`, variant: isKill ? 'danger' : 'warning' })
    if (ok) await dispatchAction('kill_process', { pid, signal, pname })
  }

  async function terminateSSHSession(user, tty) {
    const ok = await confirmAction({ title: 'Terminate SSH Session', message: t('confirm_sever_ssh', { user, tty }), confirmText: 'Terminate', variant: 'danger' })
    if (ok) await dispatchAction('terminate_session', { user, tty })
  }

  async function terminateSSHSessionFromProblem(problemId) {
    const ok = await confirmAction({ title: 'Terminate SSH Session', message: t('confirm_sever_ssh_incident'), confirmText: 'Terminate', variant: 'danger' })
    if (!ok) return
    try {
      const res = await apiFetch(`/api/problems/${problemId}/terminate-ssh`, { method: 'POST', headers: authHeaders() })
      const data = await res.json()
      if (data.ok) { toast.success(t('msg_ssh_sever_sent')); loadServerData() }
      else toast.error(t('msg_failed') + (data.detail || 'Error'))
    } catch (err) { toast.error(t('msg_conn_failed') + err.message) }
  }

  async function handleWorkspaceProblemAck(problemId) {
    try {
      const res = await apiFetch(`/api/problems/${problemId}/ack`, { method: 'POST', headers: authHeaders(true) })
      const data = await res.json()
      if (data.ok) { loadServerData(); emit('server-updated'); emit('refresh-problems') }
      else toast.error(data.detail || 'Failed to acknowledge incident')
    } catch (err) {
      console.error('Failed to acknowledge problem in workspace:', err)
      toast.error('Failed to acknowledge incident: network error')
    }
  }

  return {
    dispatchAction, restartService, handleServiceAction, handleMonitoredUpdated, handleMonitorPort,
    handleFirewallPort, handleGenericAction, handleFimAck, handleFimUnack, handleFimAckAll,
    handleUserAction, killProcess, terminateSSHSession, terminateSSHSessionFromProblem, handleWorkspaceProblemAck
  }
}
