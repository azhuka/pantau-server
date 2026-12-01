import { ref, computed, watch, onMounted, onUnmounted } from 'vue'

/**
 * Manages Linux user accounts filtering, pagination, action dropdown, and user creation state.
 */
export function useWorkspaceAccounts({ props, emit }) {
  const subView = ref('users')
  const userCategory = ref('all')
  const userFilters = [
    { id: 'all', label: 'All' },
    { id: 'regular', label: 'Regular' },
    { id: 'system', label: 'System' },
    { id: 'active', label: 'Active' },
  ]

  const showCreateForm = ref(false)
  const createForm = ref({ username: '', password: '', shell: '/bin/bash', is_sudo: false })
  const activityModalOpen = ref(false)
  const activityUsername = ref('')
  const selectedActivityAccount = computed(() =>
    (props.accountsList || []).find(a => (a.user || a.name) === activityUsername.value) || null
  )
  const search = ref('')
  const currentPage = ref(1)
  const pageSize = ref(10)
  const menuTarget = ref(null)
  const dropdownPos = ref({ top: 0, left: 0 })

  watch([userCategory, search], () => { currentPage.value = 1 })

  function isInteractiveShell(sh) {
    const s = String(sh || '').toLowerCase()
    return s.includes('bash') || s.includes('zsh') || s.endsWith('/sh')
  }

  function isProtectedUser(acc) {
    if (acc?.is_protected) return true
    const u = String(acc?.user || acc?.name || '').toLowerCase()
    return ['root', 'pantau', 'pantau-agent', 'daemon', 'bin', 'sys', 'sync', 'nobody', 'www-data', 'sshd', 'messagebus'].includes(u) || u.startsWith('systemd-')
  }

  const filteredAccounts = computed(() => (props.accountsList || []).filter(acc => {
    const hasAct = (acc.sessions || []).length > 0 || (acc.procs_count || 0) > 0
    if (userCategory.value === 'regular' && acc.is_system) return false
    if (userCategory.value === 'system' && !acc.is_system) return false
    if (userCategory.value === 'active' && !hasAct) return false
    if (search.value.trim()) {
      const q = search.value.toLowerCase()
      return `${acc.user || acc.name || ''} ${acc.uid ?? ''} ${acc.home || ''} ${acc.shell || ''} ${acc.group || ''}`.toLowerCase().includes(q)
    }
    return true
  }))

  const paginatedAccounts = computed(() => {
    if (pageSize.value === 'all') return filteredAccounts.value
    const lim = parseInt(pageSize.value, 10) || 10
    return filteredAccounts.value.slice((currentPage.value - 1) * lim, currentPage.value * lim)
  })

  const dropdownStyle = computed(() => ({
    position: 'fixed', top: `${dropdownPos.value.top}px`, left: `${dropdownPos.value.left}px`, width: '185px',
  }))

  function openMenu(acc, event) {
    if (menuTarget.value === acc) { menuTarget.value = null; return }
    const rect = event.currentTarget.getBoundingClientRect()
    dropdownPos.value = {
      top: Math.min(rect.bottom + 4, window.innerHeight - 170),
      left: Math.max(8, Math.min(rect.right - 185, window.innerWidth - 193)),
    }
    menuTarget.value = acc
  }

  function openUserActivity(username) {
    if (!username) return
    activityUsername.value = username
    activityModalOpen.value = true
  }

  function emitUserAction(action, username) {
    menuTarget.value = null
    emit('user-action', { action, params: { username } })
  }

  function submitCreateUser() {
    if (!createForm.value.username.trim() || !createForm.value.password) return
    emit('user-action', { action: 'user_create', params: { ...createForm.value, username: createForm.value.username.trim().toLowerCase() } })
    createForm.value = { username: '', password: '', shell: '/bin/bash', is_sudo: false }
    showCreateForm.value = false
  }

  const closeMenu = () => { menuTarget.value = null }
  onMounted(() => document.addEventListener('click', closeMenu))
  onUnmounted(() => document.removeEventListener('click', closeMenu))

  return {
    subView, userCategory, userFilters, showCreateForm, createForm,
    activityModalOpen, activityUsername, selectedActivityAccount,
    search, currentPage, pageSize, menuTarget,
    filteredAccounts, paginatedAccounts, dropdownStyle,
    isInteractiveShell, isProtectedUser, openMenu, openUserActivity,
    emitUserAction, submitCreateUser,
  }
}
