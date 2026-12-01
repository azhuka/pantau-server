import { ref, computed, onMounted, onUnmounted } from 'vue'
import { confirmAction, useToast } from './useToast'

/**
 * Manages cron jobs & systemd timers pagination, creation, and actions.
 */
export function useWorkspaceCron({ props, emit }) {
  const toast = useToast()

  const showAddForm = ref(false)
  const addForm = ref({ ident: '', user: 'root', schedule: '0 2 * * *', command: '' })
  const jobsPage = ref(1)
  const jobsPageSize = ref(10)
  const timersPage = ref(1)
  const timersPageSize = ref(10)
  const menuTarget = ref(null)
  const dropdownPos = ref({ top: 0, left: 0 })

  const allJobs = computed(() => props.cronData?.jobs || [])
  const allTimers = computed(() => props.cronData?.timers || [])

  const paginatedJobs = computed(() => {
    if (jobsPageSize.value === 'all') return allJobs.value
    const lim = parseInt(jobsPageSize.value, 10) || 10
    return allJobs.value.slice((jobsPage.value - 1) * lim, jobsPage.value * lim)
  })

  const paginatedTimers = computed(() => {
    if (timersPageSize.value === 'all') return allTimers.value
    const lim = parseInt(timersPageSize.value, 10) || 10
    return allTimers.value.slice((timersPage.value - 1) * lim, timersPage.value * lim)
  })

  const dropdownStyle = computed(() => ({
    position: 'fixed', top: `${dropdownPos.value.top}px`, left: `${dropdownPos.value.left}px`, width: '185px',
  }))

  function openMenu(job, event) {
    if (menuTarget.value === job) { menuTarget.value = null; return }
    const rect = event.currentTarget.getBoundingClientRect()
    dropdownPos.value = {
      top: Math.min(rect.bottom + 4, window.innerHeight - 140),
      left: Math.max(8, Math.min(rect.right - 185, window.innerWidth - 193)),
    }
    menuTarget.value = job
  }

  function applyPreset(val) {
    if (val) addForm.value.schedule = val
  }

  function submitAddCron() {
    const parts = addForm.value.schedule.trim().split(/\s+/)
    if (parts.length !== 5) {
      toast.error('Invalid cron schedule: expected 5 space-separated fields (e.g. 0 2 * * *).')
      return
    }
    emit('cron-action', {
      action: 'cron_add',
      params: {
        ident: addForm.value.ident.trim(),
        minute: parts[0], hour: parts[1], dom: parts[2], month: parts[3], dow: parts[4],
        user: addForm.value.user.trim() || 'root',
        command: addForm.value.command.trim(),
      },
    })
    addForm.value = { ident: '', user: 'root', schedule: '0 2 * * *', command: '' }
    showAddForm.value = false
  }

  async function runCron(job) {
    menuTarget.value = null
    const ok = await confirmAction({
      title: 'Run Cron Job Now',
      message: `Run command immediately as '${job.user || 'root'}':\n\n${job.command}`,
      confirmText: 'Run Now',
      variant: 'warning',
    })
    if (ok) emit('cron-action', { action: 'cron_run_now', params: { user: job.user || 'root', command: job.command } })
  }

  function toggleCron(job) {
    menuTarget.value = null
    emit('cron-action', { action: 'cron_toggle', params: { ident: job.ident, mode: job.is_enabled !== false ? 'disable' : 'enable' } })
  }

  async function deleteCron(job) {
    menuTarget.value = null
    const ok = await confirmAction({
      title: 'Delete Cron Job',
      message: `Delete managed cron job '${job.ident}'?`,
      confirmText: 'Delete',
      variant: 'danger',
    })
    if (ok) emit('cron-action', { action: 'cron_delete', params: { ident: job.ident } })
  }

  const closeMenu = () => { menuTarget.value = null }
  onMounted(() => document.addEventListener('click', closeMenu))
  onUnmounted(() => document.removeEventListener('click', closeMenu))

  return {
    showAddForm, addForm, jobsPage, jobsPageSize, timersPage, timersPageSize, menuTarget,
    allJobs, allTimers, paginatedJobs, paginatedTimers, dropdownStyle,
    openMenu, applyPreset, submitAddCron, runCron, toggleCron, deleteCron,
  }
}
