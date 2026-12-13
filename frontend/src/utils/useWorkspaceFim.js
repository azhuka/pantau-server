import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { parseUtcDate } from './formatters'
import { copyToClipboard } from './clipboard'

/**
 * Manages File Integrity Monitoring (FIM) path baselines, change events, pagination, and action menus.
 */
export function useWorkspaceFim({ props, emit }) {
  const showAddPath = ref(false)
  const newPathInput = ref('')
  const newExcludesInput = ref('')
  const editExcludesTarget = ref(null)
  const editExcludesInput = ref('')
  const copiedHash = ref('')
  const eventFilter = ref('all')
  const pathsPage = ref(1)
  const pathsPageSize = ref(10)
  const eventsPage = ref(1)
  const eventsPageSize = ref(10)
  const menuTarget = ref(null)
  const dropdownPos = ref({ top: 0, left: 0 })
  const eventMenuTarget = ref(null)
  const eventDropdownPos = ref({ top: 0, left: 0 })

  const eventFilters = [
    { id: 'all', label: 'All' },
    { id: 'new', label: 'Unacknowledged' },
    { id: 'ack', label: 'Acknowledged' },
  ]

  watch(eventFilter, () => { eventsPage.value = 1 })

  const anomalyCount = computed(() => (props.fimPaths || []).filter(p => ['CHANGED', 'MISSING', 'ERROR', 'MODIFIED'].includes(p.status)).length)
  const unackCount = computed(() => (props.fimEvents || []).filter(e => !e.acknowledged).length)

  const paginatedPaths = computed(() => {
    const list = props.fimPaths || []
    if (pathsPageSize.value === 'all') return list
    const lim = parseInt(pathsPageSize.value, 10) || 10
    return list.slice((pathsPage.value - 1) * lim, pathsPage.value * lim)
  })

  const filteredEvents = computed(() => {
    return (props.fimEvents || []).filter(e => {
      if (eventFilter.value === 'new') return !e.acknowledged
      if (eventFilter.value === 'ack') return Boolean(e.acknowledged)
      return true
    })
  })

  const paginatedEvents = computed(() => {
    if (eventsPageSize.value === 'all') return filteredEvents.value
    const lim = parseInt(eventsPageSize.value, 10) || 10
    return filteredEvents.value.slice((eventsPage.value - 1) * lim, eventsPage.value * lim)
  })

  function pathStatusClass(st) {
    if (st === 'CHANGED' || st === 'MODIFIED' || st === 'ERROR') return 'bg-rose-950 text-rose-300 border-rose-700'
    if (st === 'MISSING') return 'bg-amber-950 text-amber-300 border-amber-700'
    if (st === 'NOT_CONFIGURED') return 'bg-gray-800 text-gray-400 border-gray-700'
    return 'bg-emerald-950 text-emerald-300 border-emerald-700'
  }

  function formatTs(ts) {
    if (!ts) return '-'
    try { return parseUtcDate(ts).toLocaleString() } catch { return ts }
  }

  const dropdownStyle = computed(() => ({
    position: 'fixed', top: `${dropdownPos.value.top}px`, left: `${dropdownPos.value.left}px`, width: '175px',
  }))

  function openMenu(fp, event) {
    eventMenuTarget.value = null
    if (menuTarget.value === fp) { menuTarget.value = null; return }
    const rect = event.currentTarget.getBoundingClientRect()
    dropdownPos.value = {
      top: Math.min(rect.bottom + 4, window.innerHeight - 150),
      left: Math.max(8, Math.min(rect.right - 175, window.innerWidth - 183)),
    }
    menuTarget.value = fp
  }

  const eventDropdownStyle = computed(() => ({
    position: 'fixed', top: `${eventDropdownPos.value.top}px`, left: `${eventDropdownPos.value.left}px`, width: '175px',
  }))

  function openEventMenu(ev, event) {
    menuTarget.value = null
    if (eventMenuTarget.value === ev) { eventMenuTarget.value = null; return }
    const rect = event.currentTarget.getBoundingClientRect()
    eventDropdownPos.value = {
      top: Math.min(rect.bottom + 4, window.innerHeight - 135),
      left: Math.max(8, Math.min(rect.right - 175, window.innerWidth - 183)),
    }
    eventMenuTarget.value = ev
  }

  function execPathAction(action, path) {
    menuTarget.value = null
    emit('fim-action', { action, params: { path } })
  }

  function execEventAction(action, path) {
    eventMenuTarget.value = null
    emit('fim-action', { action, params: { path } })
  }

  function submitAddPath() {
    const p = newPathInput.value.trim()
    if (!p) return
    const excludes = newExcludesInput.value.split(',').map(s => s.trim()).filter(Boolean)
    emit('fim-action', { action: 'fim_path_add', params: { path: p, excludes } })
    newPathInput.value = ''
    newExcludesInput.value = ''
    showAddPath.value = false
  }

  function openEditExcludes(fp) {
    menuTarget.value = null
    editExcludesTarget.value = fp
    editExcludesInput.value = (fp.excludes || []).join(', ')
  }

  function submitEditExcludes() {
    if (!editExcludesTarget.value) return
    const excludes = editExcludesInput.value.split(',').map(s => s.trim()).filter(Boolean)
    emit('fim-action', { action: 'fim_path_update', params: { path: editExcludesTarget.value.path, excludes } })
    editExcludesTarget.value = null
    editExcludesInput.value = ''
  }

  async function copyHash(hash) {
    if (!hash) return
    if (await copyToClipboard(hash)) {
      copiedHash.value = hash
      setTimeout(() => { copiedHash.value = '' }, 1800)
    }
  }

  const closeMenu = () => { menuTarget.value = null; eventMenuTarget.value = null }
  onMounted(() => document.addEventListener('click', closeMenu))
  onUnmounted(() => document.removeEventListener('click', closeMenu))

  return {
    showAddPath, newPathInput, newExcludesInput, editExcludesTarget, editExcludesInput,
    copiedHash, eventFilter, pathsPage, pathsPageSize,
    eventsPage, eventsPageSize, menuTarget, eventMenuTarget, eventFilters,
    anomalyCount, unackCount, paginatedPaths, filteredEvents, paginatedEvents,
    pathStatusClass, formatTs, dropdownStyle, openMenu, eventDropdownStyle, openEventMenu,
    execPathAction, execEventAction, submitAddPath, openEditExcludes, submitEditExcludes, copyHash,
  }
}
