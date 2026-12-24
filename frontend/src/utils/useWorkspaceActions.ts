import { onBeforeUnmount, type Ref } from 'vue'
import { apiFetch, getAuthHeaders } from './api'
import { useToast, confirmAction } from './useToast'

export type TranslateFn = (key: string, params?: Record<string, string | number>) => string
export type WorkspaceActionsEmit = (event: 'server-updated' | 'refresh-problems') => void

export interface UseWorkspaceActionsParams {
  props: { isOpen: boolean }
  currentServerId: Ref<number | null>
  actionBusy: Ref<boolean>
  loadServerData: () => void | Promise<void>
  emit: WorkspaceActionsEmit
  t: TranslateFn
}

interface ActionApiResponse {
  ok?: boolean
  message?: string
  detail?: string
}

export interface KillProcessPayload {
  pid: number
  signal?: string
  pname?: string
}

function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err)
}

export function useWorkspaceActions({ props, currentServerId, actionBusy, loadServerData, emit, t }: UseWorkspaceActionsParams) {
  const toast = useToast()
  const authHeaders = (json = false) => getAuthHeaders(json ? { 'Content-Type': 'application/json' } : {})
  const refreshTimers = new Set<ReturnType<typeof setTimeout>>()

  function scheduleRefresh(delayMs: number, targetSid: number | null, clearBusy = false): void {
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

  async function dispatchAction(action: string, params: Record<string, unknown>): Promise<void> {
    const targetSid = currentServerId.value
    actionBusy.value = true
    try {
      const res = await apiFetch(`/api/servers/${targetSid}/actions`, {
        method: 'POST',
        headers: authHeaders(true),
        body: JSON.stringify({ action, params }),
      })
      const data = (await res.json()) as ActionApiResponse
      if (data.ok) {
        toast.success(data.message || 'Action queued')
        if (currentServerId.value === targetSid) loadServerData()
        scheduleRefresh(2200, targetSid, true)
        for (const delay of [6500, 12000]) {
          scheduleRefresh(delay, targetSid, false)
        }
      } else {
        actionBusy.value = false
        toast.error(t('msg_failed') + (data.detail || 'Error'))
      }
    } catch (err: unknown) {
      actionBusy.value = false
      toast.error(t('msg_conn_failed') + errorMessage(err))
    }
  }

  async function postServerApi(path: string, body: Record<string, unknown> | null, fallbackErr: string): Promise<void> {
    try {
      const res = await apiFetch(`/api/servers/${currentServerId.value}${path}`, {
        method: 'POST',
        headers: authHeaders(Boolean(body)),
        ...(body ? { body: JSON.stringify(body) } : {}),
      })
      const data = (await res.json()) as ActionApiResponse
      if (res.ok && data.ok) {
        toast.success(data.message || 'Success')
        loadServerData()
      } else {
        toast.error(data.detail || fallbackErr)
      }
    } catch (err: unknown) {
      toast.error(t('msg_conn_failed') + errorMessage(err))
    }
  }

  async function restartService(unitName: string): Promise<void> {
    const ok = await confirmAction({
      title: 'Restart Service',
      message: t('confirm_restart_service', { unit: unitName }),
      confirmText: 'Restart',
      variant: 'warning',
    })
    if (ok) await dispatchAction('restart_service', { name: unitName, unit: unitName })
  }

  async function handleServiceAction({ action, unit }: { action: string; unit: string }): Promise<void> {
    if (action === 'restart_service') return restartService(unit)
    const verbMap: Record<string, string> = {
      start_service: 'Start',
      stop_service: 'Stop',
      reload_service: 'Reload',
      enable_service: 'Enable Autostart',
      disable_service: 'Disable Autostart',
    }
    const verb = verbMap[action] || 'Execute'
    const ok = await confirmAction({
      title: `${verb} Service`,
      message: `${verb} systemd service '${unit}' on target host?`,
      confirmText: verb,
      variant: action === 'stop_service' || action === 'disable_service' ? 'danger' : 'warning',
    })
    if (ok) await dispatchAction(action, { name: unit, unit })
  }

  function handleMonitoredUpdated({ ok, message }: { ok: boolean; message?: string }): void {
    if (ok) {
      toast.success(message || 'Monitored services updated')
      loadServerData()
    } else {
      toast.error(message || 'Failed to update monitored services')
    }
  }

  const handleMonitorPort = ({ service_name, port, process_name }: { service_name: string; port: number; process_name: string }) =>
    postServerApi('/services/add', { service_name, port, process_name, is_core: true }, 'Failed to monitor port as service')

  async function handleFirewallPort({ port, rule }: { port: number | string; rule: string }): Promise<void> {
    const isDeny = rule === 'deny'
    const ok = await confirmAction({
      title: isDeny ? 'Block Port (Firewall)' : 'Allow Port (Firewall)',
      message: `${isDeny ? 'Block' : 'Allow'} traffic on port '${port}' via host firewall?`,
      confirmText: isDeny ? 'Block Port' : 'Allow Port',
      variant: isDeny ? 'danger' : 'warning',
    })
    if (ok) await dispatchAction('firewall_port_rule', { port, rule })
  }

  const handleGenericAction = ({ action, params }: { action: string; params: Record<string, unknown> }) => dispatchAction(action, params)
  const handleFimAck = (eventId: number) => postServerApi(`/fim/${eventId}/ack`, null, 'Failed to acknowledge FIM event')
  const handleFimUnack = (eventId: number) => postServerApi(`/fim/${eventId}/unack`, null, 'Failed to revert FIM acknowledgment')
  const handleFimAckAll = () => postServerApi('/fim/ack-all', null, 'Failed to acknowledge FIM events')

  async function handleUserAction({ action, params }: { action: string; params: Record<string, unknown> }): Promise<void> {
    const uname = String(params?.username || '')
    if (action === 'user_create') return dispatchAction('user_create', params)
    const verbMap: Record<string, string> = {
      user_lock: 'Lock Account',
      user_unlock: 'Unlock Account',
      user_delete: 'Delete Account',
    }
    const ok = await confirmAction({
      title: verbMap[action] || 'User Action',
      message: action === 'user_delete'
        ? `Delete Linux user '${uname}' from target host?`
        : `${verbMap[action] || action} for '${uname}'?`,
      confirmText: verbMap[action] || 'Confirm',
      variant: action === 'user_delete' ? 'danger' : 'warning',
    })
    if (ok) await dispatchAction(action, params)
  }

  async function killProcess(payload: KillProcessPayload | number): Promise<void> {
    const pid = typeof payload === 'object' ? payload.pid : payload
    const signal = typeof payload === 'object' && payload.signal ? payload.signal : 'SIGTERM'
    const pname = typeof payload === 'object' ? (payload.pname || '') : ''
    const isKill = signal === 'SIGKILL'
    const ok = await confirmAction({
      title: 'Process Signal Confirmation',
      message: isKill
        ? `Force terminate (SIGKILL) process PID ${pid} (${pname || 'process'})?`
        : `Send ${signal} to process PID ${pid} (${pname || 'process'})?`,
      confirmText: `Send ${signal}`,
      variant: isKill ? 'danger' : 'warning',
    })
    if (ok) await dispatchAction('kill_process', { pid, signal, pname })
  }

  async function terminateSSHSession(user: string, tty: string): Promise<void> {
    const ok = await confirmAction({
      title: 'Terminate SSH Session',
      message: t('confirm_sever_ssh', { user, tty }),
      confirmText: 'Terminate',
      variant: 'danger',
    })
    if (ok) await dispatchAction('terminate_session', { user, tty })
  }

  async function terminateSSHSessionFromProblem(problemId: number): Promise<void> {
    const ok = await confirmAction({
      title: 'Terminate SSH Session',
      message: t('confirm_sever_ssh_incident'),
      confirmText: 'Terminate',
      variant: 'danger',
    })
    if (!ok) return
    try {
      const res = await apiFetch(`/api/problems/${problemId}/terminate-ssh`, { method: 'POST', headers: authHeaders() })
      const data = (await res.json()) as ActionApiResponse
      if (data.ok) {
        toast.success(t('msg_ssh_sever_sent'))
        loadServerData()
      } else {
        toast.error(t('msg_failed') + (data.detail || 'Error'))
      }
    } catch (err: unknown) {
      toast.error(t('msg_conn_failed') + errorMessage(err))
    }
  }

  async function handleWorkspaceProblemAck(problemId: number): Promise<void> {
    try {
      const res = await apiFetch(`/api/problems/${problemId}/ack`, { method: 'POST', headers: authHeaders(true) })
      const data = (await res.json()) as ActionApiResponse
      if (data.ok) {
        loadServerData()
        emit('server-updated')
        emit('refresh-problems')
      } else {
        toast.error(data.detail || 'Failed to acknowledge incident')
      }
    } catch (err: unknown) {
      console.error('Failed to acknowledge problem in workspace:', err)
      toast.error('Failed to acknowledge incident: network error')
    }
  }

  return {
    dispatchAction, restartService, handleServiceAction, handleMonitoredUpdated, handleMonitorPort,
    handleFirewallPort, handleGenericAction, handleFimAck, handleFimUnack, handleFimAckAll,
    handleUserAction, killProcess, terminateSSHSession, terminateSSHSessionFromProblem, handleWorkspaceProblemAck,
  }
}
