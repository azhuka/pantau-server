import { ref, computed } from 'vue'
import { apiFetch, getAuthHeaders } from './api'
import { parseUtcDate } from './formatters'
import { useToast, confirmAction } from './useToast'

export function useWorkspaceApt({ currentServerId, server, userPerms, isServerOnline, packagesList, loadServerData, emit }) {
  const toast = useToast()

  const aptRunnerOpen = ref(false)
  const aptRunnerMinimized = ref(false)
  const aptTaskRunning = ref(false)
  const aptTaskId = ref(null)
  const aptTaskUnit = ref('APT_UPDATE')
  const aptTaskDetail = ref('')
  const aptTaskStartedAt = ref(null)
  const aptElapsedSec = ref(0)
  const refreshingPackages = ref(false)
  const pkgLogTarget = ref('')

  let aptBgPollTimer = null
  let aptElapsedTimer = null

  const aptTaskLabel = computed(() => {
    if (aptTaskUnit.value === 'APT_UPDATE') return 'Update OS Package Index'
    if (aptTaskUnit.value === 'APT_UPGRADE' || aptTaskUnit.value === 'APT_UPGRADE_INTERACT') return 'Upgrade OS Packages'
    if (aptTaskUnit.value === 'APT_FIX') return 'Repair OS Packages'
    if (aptTaskUnit.value === 'PKG_UPGRADE') return `Upgrade Package: ${aptTaskDetail.value || ''}`
    if (aptTaskUnit.value === 'PKG_CLEAN') return 'Clean Package Cache'
    return 'OS Package Operation'
  })

  const aptElapsedFormatted = computed(() => {
    const m = Math.floor(aptElapsedSec.value / 60)
    const s = aptElapsedSec.value % 60
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  })

  const authHeaders = (json = false) => getAuthHeaders(json ? { 'Content-Type': 'application/json' } : {})

  function stopAptBgPoll() {
    if (aptBgPollTimer) { clearInterval(aptBgPollTimer); aptBgPollTimer = null }
    if (aptElapsedTimer) { clearInterval(aptElapsedTimer); aptElapsedTimer = null }
  }

  async function onAptTaskCompleted() {
    aptTaskRunning.value = false
    stopAptBgPoll()
    await loadServerData()
    emit('refresh-problems')
    if (server.value) emit('server-updated', server.value)
  }

  function startAptBgPoll() {
    stopAptBgPoll()
    const updateElapsed = () => {
      if (!aptTaskStartedAt.value) return
      const ms = typeof aptTaskStartedAt.value === 'number'
        ? aptTaskStartedAt.value
        : parseUtcDate(aptTaskStartedAt.value).getTime()
      if (ms && !Number.isNaN(ms)) aptElapsedSec.value = Math.max(0, Math.floor((Date.now() - ms) / 1000))
    }
    updateElapsed()
    aptElapsedTimer = setInterval(updateElapsed, 1000)
    const targetSid = currentServerId.value
    const targetTaskId = aptTaskId.value
    const targetHostname = server.value?.hostname || 'Host'
    aptBgPollTimer = setInterval(async () => {
      if (!aptTaskRunning.value || aptRunnerOpen.value || !targetTaskId) return
      if (currentServerId.value !== targetSid) { stopAptBgPoll(); return }
      try {
        const res = await apiFetch(`/api/logs/request/${targetTaskId}`, { headers: authHeaders() })
        const data = await res.json().catch(() => ({}))
        if (currentServerId.value !== targetSid) { stopAptBgPoll(); return }
        if (res.ok && (data.status === 'success' || data.status === 'failed')) {
          stopAptBgPoll()
          aptTaskRunning.value = false
          const ok = data.status === 'success'
          toast.notify({
            type: ok ? 'success' : 'error',
            title: ok ? `${aptTaskLabel.value} Completed` : `${aptTaskLabel.value} Failed`,
            message: ok ? 'OS package operation finished. Click to view output.' : 'OS package operation failed. Click to inspect output.',
            serverName: targetHostname,
            durationSecs: aptElapsedSec.value,
            desktop: true,
            onClick: () => { aptRunnerOpen.value = true },
          })
          await onAptTaskCompleted()
        }
      } catch (err) {
        console.warn('APT background poll error:', err)
      }
    }, 2500)
  }

  async function checkActiveAptTask() {
    if (!currentServerId.value || !userPerms.value.can_apt) return
    const targetSid = currentServerId.value
    try {
      const res = await apiFetch(`/api/servers/${targetSid}/apt/active`, { headers: authHeaders() })
      const data = await res.json().catch(() => ({}))
      if (currentServerId.value !== targetSid) return
      if (res.ok && data?.active?.id) {
        const sameTask = aptTaskId.value === data.active.id
        aptTaskId.value = data.active.id
        aptTaskUnit.value = data.active.unit
        aptTaskDetail.value = data.active.detail || ''
        if (data.active.created_at) {
          aptTaskStartedAt.value = data.active.created_at
        } else if (!sameTask || !aptTaskStartedAt.value) {
          aptTaskStartedAt.value = Date.now()
        }
        aptTaskRunning.value = true
        startAptBgPoll()
      } else {
        aptTaskRunning.value = false
        stopAptBgPoll()
      }
    } catch (err) {
      console.warn('APT active task check error:', err)
    }
  }

  async function startAptTask(unit, detail = '') {
    if (!currentServerId.value || !isServerOnline(server.value)) return
    const targetSid = currentServerId.value
    try {
      const res = await apiFetch('/api/logs/request', {
        method: 'POST',
        headers: authHeaders(true),
        body: JSON.stringify({ server_id: targetSid, unit, detail: detail || undefined }),
      })
      const data = await res.json().catch(() => ({}))
      if (currentServerId.value !== targetSid) return
      if (!res.ok) {
        if (res.status === 409) {
          const activeRes = await apiFetch(`/api/servers/${targetSid}/apt/active`, { headers: authHeaders() })
          const activeData = await activeRes.json().catch(() => ({}))
          if (currentServerId.value !== targetSid) return
          if (activeData?.active?.id) {
            const sameTask = aptTaskId.value === activeData.active.id
            aptTaskId.value = activeData.active.id
            aptTaskUnit.value = activeData.active.unit
            aptTaskDetail.value = activeData.active.detail || ''
            if (activeData.active.created_at) {
              aptTaskStartedAt.value = activeData.active.created_at
            } else if (!sameTask || !aptTaskStartedAt.value) {
              aptTaskStartedAt.value = Date.now()
            }
            aptTaskRunning.value = true
            aptRunnerMinimized.value = false
            aptRunnerOpen.value = true
            startAptBgPoll()
            return
          }
        }
        toast.error(data.detail || 'Failed to start OS package operation')
        return
      }
      aptTaskId.value = data.id
      aptTaskUnit.value = unit
      aptTaskDetail.value = detail || ''
      aptTaskStartedAt.value = Date.now()
      aptTaskRunning.value = true
      aptRunnerMinimized.value = false
      aptRunnerOpen.value = true
      startAptBgPoll()
    } catch (err) {
      if (currentServerId.value === targetSid) {
        toast.error('Failed to start OS package operation: ' + (err.message || 'Error'))
      }
    }
  }

  async function triggerOSUpdate() {
    if (!isServerOnline(server.value) || aptTaskRunning.value) return
    await startAptTask('APT_UPDATE')
  }

  async function triggerOSUpgrade() {
    if (!isServerOnline(server.value) || aptTaskRunning.value || (server.value?.apt_upgradable || 0) <= 0) return
    const ok = await confirmAction({ title: 'Upgrade OS Packages', message: `Upgrade ${server.value?.apt_upgradable || 0} operating system packages on ${server.value?.hostname}?`, confirmText: 'Upgrade Packages', variant: 'warning' })
    if (ok) await startAptTask('APT_UPGRADE')
  }

  function openPackageLogs(pkgName) { if (pkgName) pkgLogTarget.value = pkgName }

  async function refreshPackagesOnDemand() {
    if (!currentServerId.value || !isServerOnline(server.value) || refreshingPackages.value) return
    refreshingPackages.value = true
    const targetSid = currentServerId.value
    try {
      const res = await apiFetch('/api/logs/request', { method: 'POST', headers: authHeaders(true), body: JSON.stringify({ server_id: targetSid, unit: 'PKG_LIST' }) })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
      for (let i = 0; i < 60; i++) {
        await new Promise(r => setTimeout(r, 600))
        if (currentServerId.value !== targetSid) return
        const poll = await apiFetch(`/api/logs/request/${data.id}`, { headers: authHeaders() })
        const pData = await poll.json().catch(() => ({}))
        if (currentServerId.value !== targetSid) return
        if (pData.status === 'success') {
          const pkgRes = await apiFetch(`/api/servers/${targetSid}/packages`, { headers: authHeaders() })
          const pkgJson = pkgRes.ok ? await pkgRes.json().catch(() => ({})) : {}
          if (currentServerId.value !== targetSid) return
          if (pkgJson.packages) packagesList.value = pkgJson.packages
          toast.success(`Package inventory refreshed (${(packagesList.value || []).length} packages)`)
          return
        }
        if (pData.status === 'failed') throw new Error(pData.result || 'Failed to scan packages on host')
      }
      throw new Error('Timed out waiting for package inventory scan')
    } catch (err) {
      toast.error('Failed to refresh packages: ' + (err.message || 'Error'))
    } finally {
      refreshingPackages.value = false
    }
  }

  async function triggerClearPackageCache(pkgName) {
    if (!pkgName || !currentServerId.value || !isServerOnline(server.value)) return
    const ok = await confirmAction({ title: 'Clear Package Cache', message: `Clear cached .deb archive files for '${pkgName}' on ${server.value?.hostname}?`, confirmText: 'Clear Cache', variant: 'warning' })
    if (!ok) return
    const targetSid = currentServerId.value
    try {
      const res = await apiFetch('/api/logs/request', { method: 'POST', headers: authHeaders(true), body: JSON.stringify({ server_id: targetSid, unit: 'PKG_CLEAR_CACHE', detail: pkgName }) })
      const data = await res.json().catch(() => ({}))
      if (currentServerId.value !== targetSid) return
      if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
      for (let i = 0; i < 20; i++) {
        await new Promise(r => setTimeout(r, 500))
        if (currentServerId.value !== targetSid) return
        const poll = await apiFetch(`/api/logs/request/${data.id}`, { headers: authHeaders() })
        const pData = await poll.json().catch(() => ({}))
        if (currentServerId.value !== targetSid) return
        if (pData.status === 'success') { toast.success(pData.result || `Package cache cleared for ${pkgName}`); return }
        if (pData.status === 'failed') throw new Error(pData.result || 'Failed to clear package cache')
      }
      throw new Error('Timed out waiting for cache cleanup')
    } catch (err) {
      if (currentServerId.value === targetSid) {
        toast.error('Failed to clear package cache: ' + (err.message || 'Error'))
      }
    }
  }

  async function triggerPackageUpgrade(pkgName) {
    if (!pkgName || !isServerOnline(server.value) || aptTaskRunning.value) return
    const ok = await confirmAction({ title: 'Upgrade Package', message: `Upgrade package '${pkgName}' on ${server.value?.hostname}?`, confirmText: 'Upgrade Package', variant: 'warning' })
    if (ok) await startAptTask('PKG_UPGRADE', pkgName)
  }

  return {
    aptRunnerOpen, aptRunnerMinimized, aptTaskRunning, aptTaskId, aptTaskUnit, aptTaskDetail,
    aptTaskStartedAt, refreshingPackages, pkgLogTarget, aptTaskLabel, aptElapsedFormatted,
    stopAptBgPoll, checkActiveAptTask, startAptTask, triggerOSUpdate, triggerOSUpgrade,
    openPackageLogs, refreshPackagesOnDemand, triggerClearPackageCache, triggerPackageUpgrade, onAptTaskCompleted
  }
}
