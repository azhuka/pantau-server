import { ref, reactive, onMounted } from 'vue'
import { confirmAction } from './useToast'

/**
 * Manages Master Control telemetry, global incident thresholds, and MySQL table optimization.
 */
export function useMasterControl() {
  const mcStatus = ref(null)
  const flashMsg = ref('')
  const flashType = ref('success')
  const savingThresholds = ref(false)
  const optimizingDb = ref(false)

  const thForm = reactive({
    cpu_warn: 85.0, cpu_average: 90.0, cpu_danger: 95.0,
    ram_warn: 85.0, ram_average: 90.0, ram_danger: 95.0,
    disk_warn: 90.0, disk_average: 92.5, disk_danger: 95.0,
    swap_warn: 80.0, swap_average: 86.0, swap_danger: 92.0,
    ssh_fail_warn: 5, ssh_fail_danger: 10,
  })

  async function loadMasterControlStatus() {
    try {
      const token = localStorage.getItem('pantau_token')
      const res = await fetch('/api/master-control/status', { headers: { Authorization: `Bearer ${token}` } })
      if (res.ok) mcStatus.value = await res.json()
    } catch (err) {
      console.error('Failed to load Master Control status:', err)
    }
  }

  async function loadThresholds() {
    try {
      const token = localStorage.getItem('pantau_token')
      const res = await fetch('/api/settings/thresholds', { headers: { Authorization: `Bearer ${token}` } })
      if (res.ok) {
        const data = await res.json()
        if (data.thresholds) Object.assign(thForm, data.thresholds)
      }
    } catch (err) {
      console.error('Failed to load thresholds:', err)
    }
  }

  async function handleSaveThresholds() {
    savingThresholds.value = true
    flashMsg.value = ''
    try {
      const token = localStorage.getItem('pantau_token')
      const res = await fetch('/api/settings/thresholds', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(thForm),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to save thresholds')
      flashType.value = 'success'
      flashMsg.value = 'Global incident thresholds updated successfully.'
    } catch (err) {
      flashType.value = 'error'
      flashMsg.value = err.message
    } finally {
      savingThresholds.value = false
    }
  }

  async function handleResetThresholds() {
    const ok = await confirmAction({
      title: 'Reset Incident Thresholds',
      message: 'Reset all incident thresholds to system defaults?',
      confirmText: 'Reset Defaults',
      variant: 'warning',
    })
    if (!ok) return
    savingThresholds.value = true
    flashMsg.value = ''
    try {
      const token = localStorage.getItem('pantau_token')
      const res = await fetch('/api/settings/thresholds/reset', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to reset thresholds')
      if (data.thresholds) Object.assign(thForm, data.thresholds)
      flashType.value = 'success'
      flashMsg.value = 'Incident thresholds reset to defaults.'
    } catch (err) {
      flashType.value = 'error'
      flashMsg.value = err.message
    } finally {
      savingThresholds.value = false
    }
  }

  async function handleOptimizeDb() {
    const ok = await confirmAction({
      title: 'Optimize Database Tables',
      message: 'Execute SQL OPTIMIZE TABLE commands to defragment and reclaim storage space?',
      confirmText: 'Optimize Now',
      variant: 'warning',
    })
    if (!ok) return
    optimizingDb.value = true
    flashMsg.value = ''
    try {
      const token = localStorage.getItem('pantau_token')
      const res = await fetch('/api/master-control/optimize-db', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to optimize database')
      flashType.value = 'success'
      flashMsg.value = data.message || 'Database optimization completed successfully.'
      loadMasterControlStatus()
    } catch (err) {
      flashType.value = 'error'
      flashMsg.value = err.message
    } finally {
      optimizingDb.value = false
    }
  }

  function getTablePercentage(sizeMb) {
    const total = mcStatus.value?.database?.total_size_mb || 0
    if (!total) return 0
    return ((sizeMb / total) * 100).toFixed(1)
  }

  onMounted(() => {
    loadMasterControlStatus()
    loadThresholds()
  })

  return {
    mcStatus, flashMsg, flashType, savingThresholds, optimizingDb, thForm,
    handleSaveThresholds, handleResetThresholds, handleOptimizeDb, getTablePercentage,
  }
}
