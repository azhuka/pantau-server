<template>
  <div class="space-y-6">
    <div class="border-b border-noc-border pb-4 flex items-center justify-between flex-wrap gap-4">
      <div>
        <h2 class="text-xs font-bold text-noc-text uppercase tracking-widest flex items-center gap-2">
          <span>{{ activeTab === 'rbac' ? t('settings_title') : t('settings_subtab_master_control') }}</span>
        </h2>
        <p class="text-xs text-noc-muted mt-1">{{ activeTab === 'rbac' ? t('settings_header_desc_rbac') : t('settings_header_desc_mc') }}</p>
      </div>

      <div class="flex items-center gap-1.5 p-1 bg-noc-surface border border-noc-border rounded-lg text-xs">
        <button @click="activeTab = 'rbac'" class="px-3 py-1.5 rounded-md transition cursor-pointer flex items-center gap-1.5 font-semibold border" :class="activeTab === 'rbac' ? 'noc-accent-active' : 'border-transparent text-noc-muted hover:text-noc-text'">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
          <span>{{ t('settings_subtab_rbac') }}</span>
        </button>
        <button v-if="profile?.is_master_admin" @click="activeTab = 'master_control'" class="px-3 py-1.5 rounded-md transition cursor-pointer flex items-center gap-1.5 font-semibold border" :class="activeTab === 'master_control' ? 'noc-accent-active' : 'border-transparent text-noc-muted hover:text-noc-text'">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
          <span>{{ t('settings_subtab_master_control') }}</span>
        </button>
      </div>
    </div>

    <div v-if="flashMsg" class="p-3 rounded-lg border text-xs flex items-center justify-between" :style="flashType === 'success' ? 'background-color: var(--status-ok-bg); border-color: var(--status-ok-border); color: var(--status-ok-text);' : 'background-color: var(--status-danger-bg); border-color: var(--status-danger-border); color: var(--status-danger-text);'">
      <span>{{ flashMsg }}</span>
      <button @click="flashMsg = ''" class="opacity-75 hover:opacity-100 ml-2 cursor-pointer" title="Dismiss" aria-label="Dismiss">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      </button>
    </div>

    <div v-if="activeTab === 'rbac'" class="space-y-6">
      <SettingsProfile2FaGrid :profile="profile" :format-time="formatTime" @edit-self="showEditSelfModal = true" @setup-2fa="showSetup2faModal = true" @regenerate-recovery="handleRegenerateRecoveryCodes" @disable-2fa="handleDisableOwn2fa" @logout-all="handleLogoutAllDevices" />
      <SettingsUsersDirectory
        v-if="profile?.is_master_admin || profile?.permissions?.can_manage_users || profile?.permissions?.can_manage_viewers"
        :users="users"
        :filtered-users="filteredUsers"
        :profile="profile"
        v-model:role-filter="userRoleFilter"
        v-model:status-filter="userStatusFilter"
        v-model:search-query="userSearchQuery"
        :can-act-on-user="canActOnUser"
        :format-time="formatTime"
        @add-user="showAddModal = true"
        @reset-filters="userRoleFilter = ''; userStatusFilter = ''; userSearchQuery = ''"
        @toggle-dropdown="toggleActionDropdown"
      />
      <TrustedSshPanel v-if="profile?.is_master_admin || (profile?.allowed_server_ids == null && profile?.permissions?.can_manage_servers)" :is-viewer="isViewerUser(profile)" />
    </div>
    <div v-else-if="activeTab === 'master_control'"><MasterControlSection /></div>

    <AddUserModal v-if="showAddModal" :permissions-meta="permissionsMeta" :servers-list="serversList" @close="showAddModal = false" @created="onUserCreated" />
    <EditSelfModal v-if="showEditSelfModal && profile" :user="profile" @close="showEditSelfModal = false" @updated="onProfileUpdated" />
    <EditPermsModal v-if="showEditPermsModal && targetPermsUser" :user="targetPermsUser" :permissions-meta="permissionsMeta" :servers-list="serversList" @close="showEditPermsModal = false" @updated="onUserUpdated" />
    <Admin2faModal v-if="showAdmin2faModal && targetAdmin2faUser" :user="targetAdmin2faUser" @close="showAdmin2faModal = false" @updated="onUserUpdated" />
    <Setup2faModal v-if="showSetup2faModal" @close="showSetup2faModal = false" @enabled="onSelf2faEnabled" />
    <ResetPasswordModal v-if="showResetModal && targetResetUser" :user="targetResetUser" @close="showResetModal = false" @reset="onPasswordReset" />
    <RecoveryCodesModal v-if="showRecoveryCodesModal" :codes="newlyGeneratedRecoveryCodes" @close="showRecoveryCodesModal = false" />

    <SettingsUserActionDropdown
      :user="activeDropdownUser"
      :profile="profile"
      :dropdown-style="dropdownStyle"
      @edit-permissions="(u) => { targetPermsUser = u; showEditPermsModal = true; closeDropdown() }"
      @reset-password="(u) => { targetResetUser = u; showResetModal = true; closeDropdown() }"
      @manage-2fa="(u) => { targetAdmin2faUser = u; showAdmin2faModal = true; closeDropdown() }"
      @toggle-status="(u) => { toggleUserStatus(u); closeDropdown() }"
      @delete-user="(u) => { deleteUser(u); closeDropdown() }"
    />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../../i18n'
import { useSettingsUsers } from '../../utils/useSettingsUsers'
import { isViewerUser, parseUtcDate } from '../../utils/formatters'
import SettingsProfile2FaGrid from './SettingsProfile2FaGrid.vue'
import SettingsUsersDirectory from './SettingsUsersDirectory.vue'
import SettingsUserActionDropdown from './SettingsUserActionDropdown.vue'
import MasterControlSection from './MasterControlSection.vue'
import TrustedSshPanel from '../common/TrustedSshPanel.vue'
import AddUserModal from './modals/AddUserModal.vue'
import EditSelfModal from './modals/EditSelfModal.vue'
import EditPermsModal from './modals/EditPermsModal.vue'
import Admin2faModal from './modals/Admin2faModal.vue'
import Setup2faModal from './modals/Setup2faModal.vue'
import ResetPasswordModal from './modals/ResetPasswordModal.vue'
import RecoveryCodesModal from './modals/RecoveryCodesModal.vue'

const { t } = useI18n()
const activeTab = ref('rbac')
const openDropdownId = ref(null)
const activeDropdownUser = ref(null)
const dropdownStyle = ref({})

const {
  profile, users, permissionsMeta, serversList, userRoleFilter, userStatusFilter, userSearchQuery,
  filteredUsers, flashMsg, flashType, showAddModal, showEditSelfModal, showEditPermsModal, targetPermsUser,
  showAdmin2faModal, targetAdmin2faUser, showSetup2faModal, showRecoveryCodesModal, newlyGeneratedRecoveryCodes,
  showResetModal, targetResetUser, loadMetadata, loadProfile, loadUsers,
  handleRegenerateRecoveryCodes, handleDisableOwn2fa, handleLogoutAllDevices, toggleUserStatus, deleteUser
} = useSettingsUsers(t)

const closeDropdown = () => { openDropdownId.value = null; activeDropdownUser.value = null }
const canActOnUser = (u) => Boolean(u && profile.value && (profile.value.is_master_admin || profile.value.permissions?.can_manage_users || (profile.value.permissions?.can_manage_viewers && u.role === 'viewer')))

function toggleActionDropdown(user, event) {
  if (openDropdownId.value === user.id) { closeDropdown(); return }
  openDropdownId.value = user.id
  activeDropdownUser.value = user
  if (event?.currentTarget) {
    const rect = event.currentTarget.getBoundingClientRect()
    const vh = window.innerHeight
    const isDropup = (vh - rect.bottom < 190) && (rect.top > vh - rect.bottom)
    const rightOffset = Math.max(8, window.innerWidth - rect.right)
    dropdownStyle.value = isDropup
      ? { position: 'fixed', bottom: `${Math.max(8, vh - rect.top + 4)}px`, right: `${rightOffset}px`, zIndex: 100005, minWidth: '175px' }
      : { position: 'fixed', top: `${Math.max(8, rect.bottom + 4)}px`, right: `${rightOffset}px`, zIndex: 100005, minWidth: '175px' }
  }
}

const onSelf2faEnabled = () => { loadProfile(); loadUsers(); flashType.value = 'success'; flashMsg.value = 'Two-factor authentication (2FA) has been enabled for your account.' }
const onUserCreated = (u) => { flashType.value = 'success'; flashMsg.value = `User '${u.username}' created.`; loadUsers() }
const onProfileUpdated = async () => { flashType.value = 'success'; flashMsg.value = 'Credentials updated.'; await loadProfile(); await loadUsers() }
const onUserUpdated = async (u) => { flashType.value = 'success'; flashMsg.value = 'User settings updated.'; await loadUsers(); if (profile.value && u?.id === profile.value.id) await loadProfile() }
const onPasswordReset = () => { showResetModal.value = false; flashType.value = 'success'; flashMsg.value = 'Password reset.' }

function formatTime(iso) {
  if (!iso) return 'Never'
  try { const d = parseUtcDate(iso); return isNaN(d.getTime()) ? iso : d.toLocaleString('en-US', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) } catch { return iso }
}

onMounted(() => {
  window.addEventListener('click', closeDropdown); window.addEventListener('scroll', closeDropdown, true); window.addEventListener('resize', closeDropdown)
  loadMetadata(); loadProfile(); loadUsers()
})
onUnmounted(() => { window.removeEventListener('click', closeDropdown); window.removeEventListener('scroll', closeDropdown, true); window.removeEventListener('resize', closeDropdown) })
</script>
