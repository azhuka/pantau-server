import { ref, computed } from 'vue'
import { apiFetch } from './api'
import { useToast, confirmAction } from './useToast'

export function useSettingsUsers(t) {
  const toast = useToast()
  const profile = ref(null)
  const users = ref([])
  const permissionsMeta = ref({})
  const serversList = ref([])
  const userRoleFilter = ref('')
  const userStatusFilter = ref('')
  const userSearchQuery = ref('')
  const flashMsg = ref('')
  const flashType = ref('success')

  const showAddModal = ref(false)
  const showEditSelfModal = ref(false)
  const showEditPermsModal = ref(false)
  const targetPermsUser = ref(null)
  const showAdmin2faModal = ref(false)
  const targetAdmin2faUser = ref(null)
  const showSetup2faModal = ref(false)
  const showRecoveryCodesModal = ref(false)
  const newlyGeneratedRecoveryCodes = ref([])
  const showResetModal = ref(false)
  const targetResetUser = ref(null)

  const filteredUsers = computed(() => users.value.filter((u) => {
    if (userRoleFilter.value && u.role !== userRoleFilter.value) return false
    if (userStatusFilter.value === 'active' && !u.is_active) return false
    if (userStatusFilter.value === 'disabled' && u.is_active) return false
    if (userSearchQuery.value && !u.username.toLowerCase().includes(userSearchQuery.value.toLowerCase().trim())) return false
    return true
  }))

  async function loadMetadata() {
    try {
      const res = await apiFetch('/api/users/metadata')
      if (res.ok) { const d = await res.json(); permissionsMeta.value = d.permissions || {}; serversList.value = d.servers || [] }
    } catch (err) { console.error('Failed to load user metadata:', err) }
  }

  async function loadProfile() {
    try {
      const res = await apiFetch('/api/users/profile')
      if (res.ok) profile.value = await res.json()
    } catch (err) { console.error('Failed to load profile:', err) }
  }

  async function loadUsers() {
    try {
      const res = await apiFetch('/api/users')
      if (res.ok) users.value = await res.json()
    } catch (err) { console.error('Failed to load users list:', err) }
  }

  async function handleRegenerateRecoveryCodes() {
    const pwd = await confirmAction({
      title: 'Regenerate Recovery Codes',
      message: t('settings_confirm_regenerate') || 'Generating new recovery codes will immediately invalidate all existing backup codes. Enter your password to continue:',
      confirmText: 'Regenerate',
      variant: 'warning',
      requirePassword: true,
      passwordLabel: 'Account Password',
    })
    if (!pwd) return
    try {
      const res = await apiFetch('/api/users/2fa/regenerate-recovery', { method: 'POST', body: JSON.stringify({ password: pwd }) })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to regenerate recovery codes')
      newlyGeneratedRecoveryCodes.value = data.recovery_codes || []
      showRecoveryCodesModal.value = true
      await loadProfile()
    } catch (err) { toast.error(err.message) }
  }

  async function handleDisableOwn2fa() {
    const pwd = await confirmAction({ title: 'Disable Two-Factor Authentication', message: t('settings_enter_pwd_disable_2fa') || 'Enter your account password to disable 2FA:', confirmText: 'Disable 2FA', variant: 'danger', requirePassword: true, passwordLabel: 'Account Password' })
    if (!pwd) return
    try {
      const res = await apiFetch('/api/users/2fa/disable', { method: 'POST', body: JSON.stringify({ password: pwd }) })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to disable 2FA')
      loadProfile(); loadUsers()
      flashType.value = 'success'; flashMsg.value = '2FA has been disabled successfully.'
    } catch (err) { toast.error(err.message) }
  }

  async function handleLogoutAllDevices() {
    const ok = await confirmAction({
      title: 'Logout All Devices',
      message: 'Revoke every active session for your account across all browsers and devices? You will need to sign in again.',
      confirmText: 'Logout All',
      variant: 'danger',
    })
    if (!ok) return
    try {
      const res = await apiFetch('/api/auth/logout-all', { method: 'POST' })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.detail || 'Failed to revoke sessions')
      window.location.reload()
    } catch (err) { toast.error(err.message) }
  }

  async function toggleUserStatus(u) {
    const targetState = u.is_active ? 0 : 1
    const ok = await confirmAction({ title: targetState ? 'Activate User' : 'Lock User', message: `Are you sure you want to ${targetState ? 'activate' : 'lock'} user '${u.username}'?`, confirmText: targetState ? 'Activate' : 'Lock', variant: targetState ? 'primary' : 'warning' })
    if (!ok) return
    try {
      const res = await apiFetch(`/api/users/${u.id}/status`, { method: 'PUT', body: JSON.stringify({ is_active: targetState }) })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to update user status')
      flashType.value = 'success'; flashMsg.value = `Status for '${u.username}' updated successfully.`; loadUsers()
    } catch (err) { flashType.value = 'error'; flashMsg.value = err.message }
  }

  async function deleteUser(u) {
    const ok = await confirmAction({ title: 'Delete User Account', message: `Permanently delete user account '${u.username}'? All active sessions will be terminated.`, confirmText: 'Delete User', variant: 'danger' })
    if (!ok) return
    try {
      const res = await apiFetch(`/api/users/${u.id}`, { method: 'DELETE' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to delete user')
      flashType.value = 'success'; flashMsg.value = `User '${u.username}' has been deleted.`; loadUsers()
    } catch (err) { flashType.value = 'error'; flashMsg.value = err.message }
  }

  return {
    profile, users, permissionsMeta, serversList, userRoleFilter, userStatusFilter, userSearchQuery,
    filteredUsers, flashMsg, flashType, showAddModal, showEditSelfModal, showEditPermsModal, targetPermsUser,
    showAdmin2faModal, targetAdmin2faUser, showSetup2faModal, showRecoveryCodesModal, newlyGeneratedRecoveryCodes,
    showResetModal, targetResetUser, loadMetadata, loadProfile, loadUsers,
    handleRegenerateRecoveryCodes, handleDisableOwn2fa, handleLogoutAllDevices, toggleUserStatus, deleteUser
  }
}
