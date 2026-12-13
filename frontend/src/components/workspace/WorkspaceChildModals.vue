<template>
  <div>
    <WorkspaceGuardrailModal
      :is-open="showGuardrailModal"
      :action="guardrailAction"
      :server="server"
      :require-totp="Boolean(currentUser?.totp_enabled || userHasTotp)"
      @close="$emit('update:showGuardrailModal', false)"
      @executed="$emit('reload')"
    />

    <RemoteFileManagerModal
      :open="showFileManagerModal"
      :server="server || { id: serverId, hostname: server?.hostname || 'Server', ip_address: server?.ip_address }"
      :initial-path="fileManagerInitialPath"
      :lease-seconds="fileManagerLeaseSeconds"
      @close="$emit('file-manager-closed')"
      @lease-expired="$emit('file-manager-lease-expired')"
      @open-terminal="$emit('open-terminal-from-fm')"
    />

    <WorkspaceMaintenanceModal
      :is-open="showMaintenanceModal"
      :server="server"
      @close="$emit('update:showMaintenanceModal', false)"
      @updated="$emit('maintenance-updated', $event)"
    />

    <TerminalUnlockModal
      :is-open="showTerminalUnlockModal"
      :server="server"
      :user-has-totp="userHasTotp"
      @close="$emit('update:showTerminalUnlockModal', false)"
      @unlocked="$emit('terminal-unlocked', $event)"
    />
    <TerminalUnlockModal
      :is-open="showFileManagerUnlockModal"
      mode="file_manager"
      :server="server"
      :user-has-totp="userHasTotp"
      @close="$emit('update:showFileManagerUnlockModal', false)"
      @unlocked="$emit('file-manager-unlocked', $event)"
    />

    <TerminalCloseConfirmModal
      :is-open="showTerminalCloseModal"
      @close="$emit('update:showTerminalCloseModal', false)"
      @confirm="$emit('confirm-close-terminal')"
    />

    <TerminalLockConfirmModal
      :is-open="showTerminalLockModal"
      :server="server"
      @close="$emit('update:showTerminalLockModal', false)"
      @confirm="$emit('confirm-lock-terminal')"
    />

    <PackageLogsModal
      :server-id="serverId"
      :pkg-name="pkgLogTarget"
      :is-online="isOnline"
      @close="$emit('update:pkgLogTarget', '')"
    />

    <ServerFullReportModal
      :is-open="showReportModal"
      :server-id="serverId"
      :server="server"
      @close="showReportModal = false"
    />

    <EditHostModal
      :is-open="showEditModal"
      :server="server"
      :current-user="currentUser"
      @close="showEditModal = false"
      @updated="$emit('server-updated')"
    />

    <DeleteHostModal
      :is-open="showDeleteModal"
      :server="server"
      @close="showDeleteModal = false"
      @deleted="$emit('server-deleted')"
    />

    <AiAdvisoryModal
      :is-open="aiOpen"
      :title="`AI Health Summary: ${server?.hostname || 'Host'}`"
      :loading="aiLoading"
      :error-msg="aiError"
      :analysis="aiAnalysis"
      :meta-label="aiMeta"
      :allow-refresh="currentUser?.role !== 'viewer'"
      @close="closeAiModal"
      @refresh="openAiHealthModal(true)"
    />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import RemoteFileManagerModal from './RemoteFileManagerModal.vue'
import WorkspaceGuardrailModal from './WorkspaceGuardrailModal.vue'
import WorkspaceMaintenanceModal from './WorkspaceMaintenanceModal.vue'
import ServerFullReportModal from './ServerFullReportModal.vue'
import EditHostModal from '../assets/modals/EditHostModal.vue'
import DeleteHostModal from '../assets/modals/DeleteHostModal.vue'
import PackageLogsModal from './tabs/PackageLogsModal.vue'
import TerminalUnlockModal from '../terminal/TerminalUnlockModal.vue'
import TerminalCloseConfirmModal from '../terminal/TerminalCloseConfirmModal.vue'
import TerminalLockConfirmModal from '../terminal/TerminalLockConfirmModal.vue'
import AiAdvisoryModal from '../common/AiAdvisoryModal.vue'
import { useAiAdvisoryModal } from '../../utils/useAiAdvisoryModal'

const showReportModal = ref(false)
const showEditModal = ref(false)
const showDeleteModal = ref(false)

const {
  isOpen: aiOpen,
  loading: aiLoading,
  errorMsg: aiError,
  analysis: aiAnalysis,
  metaLabel: aiMeta,
  runRequest: runAiRequest,
  closeModal: closeAiModal,
} = useAiAdvisoryModal()

const props = defineProps({
  serverId: { type: Number, default: null },
  server: { type: Object, default: null },
  currentUser: { type: Object, default: null },
  userHasTotp: { type: Boolean, default: false },
  isOnline: { type: Boolean, default: false },
  showGuardrailModal: { type: Boolean, default: false },
  guardrailAction: { type: String, default: 'reboot' },
  showFileManagerModal: { type: Boolean, default: false },
  fileManagerInitialPath: { type: String, default: '' },
  fileManagerLeaseSeconds: { type: Number, default: 0 },
  showMaintenanceModal: { type: Boolean, default: false },
  showTerminalUnlockModal: { type: Boolean, default: false },
  showFileManagerUnlockModal: { type: Boolean, default: false },
  showTerminalCloseModal: { type: Boolean, default: false },
  showTerminalLockModal: { type: Boolean, default: false },
  pkgLogTarget: { type: String, default: '' }
})

function openAiHealthModal(forceRefresh = false) {
  if (props.currentUser?.role === 'viewer' || !props.serverId) return
  const suffix = forceRefresh ? '?force_refresh=true' : ''
  runAiRequest(`/api/servers/${props.serverId}/ai-health-summary${suffix}`)
}

defineExpose({
  openReportModal: () => { showReportModal.value = true },
  openEditModal: () => { showEditModal.value = true },
  openDeleteModal: () => { showDeleteModal.value = true },
  openAiHealthModal,
})

defineEmits([
  'update:showGuardrailModal', 'update:showFileManagerModal', 'update:showMaintenanceModal',
  'update:showTerminalUnlockModal', 'update:showFileManagerUnlockModal',
  'update:showTerminalCloseModal', 'update:showTerminalLockModal', 'update:pkgLogTarget',
  'reload', 'open-terminal-from-fm', 'maintenance-updated', 'server-updated', 'server-deleted',
  'terminal-unlocked', 'file-manager-unlocked', 'file-manager-lease-expired', 'file-manager-closed', 'confirm-close-terminal', 'confirm-lock-terminal'
])
</script>
