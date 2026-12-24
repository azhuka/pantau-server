<template>
  <div v-if="isOpen && !isMinimized" class="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-2 sm:p-4 transition-all duration-200">
    <div
      :class="['bg-noc-surface border border-slate-700/80 rounded-lg flex flex-col overflow-hidden shadow-lg transition-all duration-200', isMaximized ? 'w-full h-full' : 'w-full max-w-[1440px] h-[90vh]']"
      @click="showHostDropdown = false"
    >
      <WorkspaceTitlebar
        :server="server"
        :current-user="currentUser"
        :permissions="userPerms"
        :is-online="isServerOnline(server)"
        :loading="loading"
        :is-maximized="isMaximized"
        v-model:show-host-dropdown="showHostDropdown"
        v-model:host-search-query="hostSearchQuery"
        :filtered-hosts="filteredHosts"
        :current-server-id="currentServerId"
        @toggle-maximize="isMaximized = !isMaximized"
        @open-maintenance="showMaintenanceModal = true"
        @open-report="childModalsRef?.openReportModal()"
        @edit-server="childModalsRef?.openEditModal()"
        @delete-server="childModalsRef?.openDeleteModal()"
        @refresh="refreshData"
        @navigate-host="navigateHost"
        @select-host="selectHost"
        @minimize="$emit('minimize')"
        @close="handleClose"
      />

      <WorkspaceCommandDeck
        :server="server"
        :permissions="userPerms"
        :is-online="isServerOnline(server)"
        :is-terminal-open="isTerminalOpen"
        :apt-task-running="aptTaskRunning"
        :is-viewer="currentUser?.role === 'viewer'"
        @open-ai-health="childModalsRef?.openAiHealthModal(false)"
        @open-terminal="openTerminalModal"
        @open-file-manager="openFileManagerAtPath('')"
        @open-maintenance="showMaintenanceModal = true"
        @os-update="triggerOSUpdate"
        @os-upgrade="triggerOSUpgrade"
        @guardrail-confirm="openGuardrailConfirm"
      />

      <div v-if="isTerminalOpen && server" class="px-4 bg-noc-surface border-b border-slate-800">
        <ServerWorkspaceTerminal :key="server.id" ref="workspaceTerminalRef" :server="server" :lease-seconds="terminalLeaseSeconds" @request-close="showTerminalCloseModal = true" @request-lock="showTerminalLockModal = true" @lease-expired="handleTerminalLeaseExpired" />
      </div>
      <AptTaskRunnerModal
        :is-open="aptRunnerOpen"
        :minimized="aptRunnerMinimized"
        :server-id="currentServerId"
        :hostname="server?.hostname"
        :task-id="aptTaskId"
        :task-unit="aptTaskUnit"
        :task-detail="aptTaskDetail"
        :started-at="aptTaskStartedAt"
        :can-server-control="Boolean(userPerms.can_server_control)"
        @minimize="aptRunnerMinimized = true"
        @maximize="aptRunnerMinimized = false"
        @close="aptRunnerOpen = false; aptRunnerMinimized = false"
        @completed="onAptTaskCompleted"
        @trigger-upgrade="triggerOSUpgrade"
        @trigger-fix="startAptTask('APT_FIX')"
        @trigger-reboot="aptRunnerOpen = false; aptRunnerMinimized = false; openGuardrailConfirm('reboot')"
      />
      <WorkspaceAptBanners :server="server" :apt-task-running="aptTaskRunning" :apt-runner-open="aptRunnerOpen" :apt-task-label="aptTaskLabel" :apt-elapsed-formatted="aptElapsedFormatted" :active-sub-tab="activeSubTab" @view-output="aptRunnerOpen = true" @view-packages="activeSubTab = 'packages'" />

      <div class="flex-1 flex flex-col md:flex-row min-h-0 overflow-hidden">
        <WorkspaceSubTabsBar :sub-tabs="subTabs" v-model:active-sub-tab="activeSubTab" />

        <div class="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4 min-w-0">
          <div v-if="loading && !server" class="py-24 text-center text-gray-400 text-xs font-mono">
            <div class="mb-3 flex justify-center">
              <svg class="w-8 h-8 animate-spin text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 21h5v-5"/></svg>
            </div>
            <div>{{ t('ws_loading_telemetry') }}</div>
          </div>

          <WorkspaceTabsBody
            v-else-if="server"
            v-model:active-sub-tab="activeSubTab"
            :server-id="currentServerId"
            :server="server"
            :current-user="currentUser"
            :permissions="userPerms"
            :is-online="isServerOnline(server)"
            :action-busy="actionBusy"
            :apt-task-running="aptTaskRunning"
            :refreshing-packages="refreshingPackages"
            :initial-log-source="initialLogSource"
            :server-problems="serverProblems"
            :services-list="servicesList"
            :monitored-services-list="monitoredServicesList"
            :available-logs-list="availableLogsList"
            :ports-list="portsList"
            :processes-list="processesList"
            :firewall-data="firewallData"
            :active-ssh-sessions="activeSSHSessions"
            :accounts-list="accountsList"
            :groups-list="groupsList"
            :cron-data="cronData"
            :fim-paths-list="fimPathsList"
            :fim-events-list="fimEventsList"
            :packages-list="packagesList"
            :ssl-certs-list="sslCertsList"
            :logs-list="logsList"
            @open-report="childModalsRef?.openReportModal()"
          @edit-server="childModalsRef?.openEditModal()"
          @delete-server="childModalsRef?.openDeleteModal()"
          @refresh="refreshData"
            @refresh-problems="refreshData(); emit('refresh-problems')"
            @open-file-manager="openFileManagerAtPath"
            @terminate-ssh-problem="terminateSSHSessionFromProblem"
            @ack-problem="handleWorkspaceProblemAck"
            @service-action="handleServiceAction"
            @monitored-updated="handleMonitoredUpdated"
            @open-logs-tab="src => { initialLogSource = src; activeSubTab = 'logs' }"
            @monitor-port="handleMonitorPort"
            @kill-process="killProcess"
            @firewall-port="handleFirewallPort"
            @generic-action="handleGenericAction"
            @terminate-ssh="terminateSSHSession"
            @user-action="handleUserAction"
            @fim-ack="handleFimAck"
            @fim-unack="handleFimUnack"
            @fim-ack-all="handleFimAckAll"
            @upgrade-package="triggerPackageUpgrade"
            @upgrade-all="triggerOSUpgrade"
            @refresh-packages="refreshPackagesOnDemand"
            @clear-cache="triggerClearPackageCache"
            @view-logs="openPackageLogs"
          />
        </div>
      </div>

      <div class="bg-noc-surface border-t border-cyan-500/20 px-4 py-2 flex items-center justify-between text-xs text-gray-400 font-mono shrink-0 select-none">
        <div>
          <span>Host #{{ server?.id }}</span>
          <span class="mx-2 text-gray-600">·</span>
          <span>HOTKEYS: <kbd class="px-1.5 py-0.2 bg-gray-900 border border-gray-700 rounded text-cyan-300 font-bold">[</kbd> PREV / <kbd class="px-1.5 py-0.2 bg-gray-900 border border-gray-700 rounded text-cyan-300 font-bold">]</kbd> NEXT / <kbd class="px-1.5 py-0.2 bg-gray-900 border border-gray-700 rounded text-cyan-300 font-bold">ESC</kbd> {{ t('shelf_close') }}</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="w-1.5 h-1.5 rounded-full" :class="isServerOnline(server) ? 'bg-emerald-400' : 'bg-rose-500'"></span>
          <span class="font-bold" :class="isServerOnline(server) ? 'text-emerald-400' : 'text-rose-400'">
            {{ isServerOnline(server) ? 'Agent Online' : 'Host Offline' }}
          </span>
        </div>
      </div>
    </div>

    <WorkspaceChildModals
      ref="childModalsRef"
      :server-id="currentServerId"
      :server="server"
      :current-user="currentUser"
      :user-has-totp="userHasTotp"
      :is-online="isServerOnline(server)"
      v-model:show-guardrail-modal="showGuardrailModal"
      :guardrail-action="guardrailAction"
      v-model:show-file-manager-modal="showFileManagerModal"
      :file-manager-initial-path="fileManagerInitialPath"
      :file-manager-lease-seconds="fileManagerLeaseSeconds"
      v-model:show-maintenance-modal="showMaintenanceModal"
      v-model:show-terminal-unlock-modal="showTerminalUnlockModal"
      v-model:show-file-manager-unlock-modal="showFileManagerUnlockModal"
      v-model:show-terminal-close-modal="showTerminalCloseModal"
      v-model:show-terminal-lock-modal="showTerminalLockModal"
      v-model:pkg-log-target="pkgLogTarget"
      @reload="refreshData"
      @open-terminal-from-fm="openTerminalFromFileManager"
      @maintenance-updated="onMaintenanceUpdated"
      @terminal-unlocked="onTerminalUnlocked"
      @file-manager-unlocked="onFileManagerUnlocked"
      @file-manager-lease-expired="handleFileManagerLeaseExpired"
      @file-manager-closed="onFileManagerClosed"
      @confirm-close-terminal="confirmCloseTerminal"
      @confirm-lock-terminal="confirmLockTerminal"
      @server-updated="refreshData(); emit('server-updated')"
      @server-deleted="emit('server-updated'); handleClose()"
    />
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useI18n } from '../i18n'
import { isServerOnline } from '../utils/formatters'
import AptTaskRunnerModal from './workspace/AptTaskRunnerModal.vue'
import ServerWorkspaceTerminal from './terminal/ServerWorkspaceTerminal.vue'
import WorkspaceTitlebar from './workspace/WorkspaceTitlebar.vue'
import WorkspaceCommandDeck from './workspace/WorkspaceCommandDeck.vue'
import WorkspaceAptBanners from './workspace/WorkspaceAptBanners.vue'
import WorkspaceSubTabsBar from './workspace/WorkspaceSubTabsBar.vue'
import WorkspaceTabsBody from './workspace/WorkspaceTabsBody.vue'
import WorkspaceChildModals from './workspace/WorkspaceChildModals.vue'
import { useWorkspaceState } from '../utils/useWorkspaceState'
import { useWorkspaceModalNav } from '../utils/useWorkspaceModalNav'
import { useWorkspaceApt } from '../utils/useWorkspaceApt'
import { useWorkspaceActions } from '../utils/useWorkspaceActions'
import { useWorkspaceConsole } from '../utils/useWorkspaceConsole'

const props = defineProps({
  isOpen: Boolean, isMinimized: Boolean, serverId: Number,
  initialFloatingTool: { type: String, default: '' },
  assetsList: { type: Array, default: () => [] },
  currentUser: { type: Object, default: null }
})

const emit = defineEmits(['close', 'minimize', 'switch-server', 'open-terminal', 'server-updated', 'refresh-problems'])
const { t } = useI18n(); const childModalsRef = ref(null)
const currentServerId = ref(props.serverId), isMaximized = ref(false), showHostDropdown = ref(false), hostSearchQuery = ref('')
const actionBusy = ref(false), activeSubTab = ref('overview'), initialLogSource = ref('')
const showGuardrailModal = ref(false), guardrailAction = ref('reboot'), showMaintenanceModal = ref(false)

const {
  loading, server, servicesList, monitoredServicesList, processesList, portsList,
  accountsList, groupsList, serverProblems, firewallData, cronData, packagesList,
  sslCertsList, logsList, availableLogsList, fimPathsList, fimEventsList,
  userPerms, activeSSHSessions, subTabs, allAssets, filteredHosts, loadServerData, ensureTabLoaded
} = useWorkspaceState({ props, currentServerId, hostSearchQuery, activeSubTab, t })

watch(activeSubTab, (tabId) => {
  ensureTabLoaded(tabId)
})

const {
  isTerminalOpen, showTerminalUnlockModal, showTerminalCloseModal, showTerminalLockModal,
  workspaceTerminalRef, userHasTotp, terminalLeaseSeconds, showFileManagerModal, showFileManagerUnlockModal, fileManagerLeaseSeconds,
  stopLeaseCountdown, openTerminalModal, openTerminalFromFileManager, onTerminalUnlocked, handleTerminalLeaseExpired,
  confirmCloseTerminal, confirmLockTerminal, openFileManagerModal, onFileManagerUnlocked,
  handleFileManagerLeaseExpired, onFileManagerClosed, stopFileManagerLeaseCountdown
} = useWorkspaceConsole({ currentServerId, server, t })
const fileManagerInitialPath = ref('')
function openFileManagerAtPath(targetPath) {
  fileManagerInitialPath.value = targetPath || ''
  openFileManagerModal()
}
const {
  aptRunnerOpen, aptRunnerMinimized, aptTaskRunning, aptTaskId, aptTaskUnit, aptTaskDetail,
  aptTaskStartedAt, refreshingPackages, pkgLogTarget, aptTaskLabel, aptElapsedFormatted,
  stopAptBgPoll, checkActiveAptTask, startAptTask, triggerOSUpdate, triggerOSUpgrade,
  openPackageLogs, refreshPackagesOnDemand, triggerClearPackageCache, triggerPackageUpgrade, onAptTaskCompleted
} = useWorkspaceApt({ currentServerId, server, userPerms, isServerOnline, packagesList, loadServerData: () => loadServerData(checkActiveAptTask), emit })
const refreshData = (opts) => loadServerData(checkActiveAptTask, opts)
const {
  handleServiceAction, handleMonitoredUpdated, handleMonitorPort, handleFirewallPort,
  handleGenericAction, handleFimAck, handleFimUnack, handleFimAckAll, handleUserAction,
  killProcess, terminateSSHSession, terminateSSHSessionFromProblem, handleWorkspaceProblemAck
} = useWorkspaceActions({ props, currentServerId, actionBusy, loadServerData: refreshData, emit, t })
// Handles 'Escape' & host switching via useWorkspaceModalNav
const { handleClose, selectHost, navigateHost, openGuardrailConfirm, onMaintenanceUpdated } = useWorkspaceModalNav({
  props, emit, currentServerId, showHostDropdown, allAssets,
  isTerminalOpen, workspaceTerminalRef, stopLeaseCountdown, stopFileManagerLeaseCountdown, stopAptBgPoll,
  refreshData, server, guardrailAction, showGuardrailModal,
  modalRefs: { showTerminalLockModal, showTerminalCloseModal, showFileManagerUnlockModal, showTerminalUnlockModal, showGuardrailModal, showMaintenanceModal },
  showFileManagerModal, subTabs, activeSubTab, openTerminalModal, openFileManagerModal, showMaintenanceModal,
})
</script>
