<template>
  <div v-if="isOpen && !isMinimized" class="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-2 sm:p-4 transition-all duration-200">
    <div
      :class="['bg-[#090e1c] border border-cyan-500/40 rounded-xl shadow-[0_0_50px_rgba(0,0,0,0.9)] flex flex-col overflow-hidden transition-all duration-200', isMaximized ? 'w-full h-full' : 'w-full max-w-[1440px] h-[90vh]']"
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
        @open-terminal="openTerminalModal"
        @open-file-manager="openFileManagerModal"
        @open-maintenance="showMaintenanceModal = true"
        @os-update="triggerOSUpdate"
        @os-upgrade="triggerOSUpgrade"
        @guardrail-confirm="openGuardrailConfirm"
      />

      <div v-if="isTerminalOpen && server" class="px-4 bg-[#080d1a] border-b border-cyan-500/20">
        <ServerWorkspaceTerminal ref="workspaceTerminalRef" :server="server" :lease-seconds="terminalLeaseSeconds" @request-close="showTerminalCloseModal = true" @request-lock="showTerminalLockModal = true" />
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
        @minimize="aptRunnerMinimized = true"
        @maximize="aptRunnerMinimized = false"
        @close="aptRunnerOpen = false; aptRunnerMinimized = false"
        @completed="onAptTaskCompleted"
        @trigger-upgrade="triggerOSUpgrade"
        @trigger-fix="startAptTask('APT_FIX')"
      />

      <WorkspaceAptBanners :server="server" :apt-task-running="aptTaskRunning" :apt-runner-open="aptRunnerOpen" :apt-task-label="aptTaskLabel" :apt-elapsed-formatted="aptElapsedFormatted" @view-output="aptRunnerOpen = true" @view-packages="activeSubTab = 'packages'" />
      <WorkspaceSubTabsBar :sub-tabs="subTabs" v-model:active-sub-tab="activeSubTab" />

      <div class="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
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
          @refresh="refreshData"
          @refresh-problems="refreshData(); emit('refresh-problems')"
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

      <div class="bg-[#080d19] border-t border-cyan-500/20 px-4 py-2 flex items-center justify-between text-xs text-gray-400 font-mono shrink-0 select-none">
        <div>
          <span>HOST_ID: #{{ server?.id }}</span>
          <span class="mx-2 text-gray-600">·</span>
          <span>HOTKEYS: <kbd class="px-1.5 py-0.2 bg-gray-900 border border-gray-700 rounded text-cyan-300 font-bold">[</kbd> PREV / <kbd class="px-1.5 py-0.2 bg-gray-900 border border-gray-700 rounded text-cyan-300 font-bold">]</kbd> NEXT / <kbd class="px-1.5 py-0.2 bg-gray-900 border border-gray-700 rounded text-cyan-300 font-bold">ESC</kbd> {{ t('shelf_close') }}</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 beacon-live"></span>
          <span class="text-emerald-400 font-bold">SECURE CONNECTION ACTIVE</span>
        </div>
      </div>
    </div>

    <WorkspaceChildModals
      :server-id="currentServerId"
      :server="server"
      :current-user="currentUser"
      :user-has-totp="userHasTotp"
      :is-online="isServerOnline(server)"
      v-model:show-guardrail-modal="showGuardrailModal"
      :guardrail-action="guardrailAction"
      v-model:show-file-manager-modal="showFileManagerModal"
      v-model:show-maintenance-modal="showMaintenanceModal"
      v-model:show-terminal-unlock-modal="showTerminalUnlockModal"
      v-model:show-file-manager-unlock-modal="showFileManagerUnlockModal"
      v-model:show-terminal-close-modal="showTerminalCloseModal"
      v-model:show-terminal-lock-modal="showTerminalLockModal"
      v-model:pkg-log-target="pkgLogTarget"
      @reload="refreshData"
      @open-terminal-from-fm="openTerminalModal"
      @maintenance-updated="onMaintenanceUpdated"
      @terminal-unlocked="onTerminalUnlocked"
      @file-manager-unlocked="showFileManagerModal = true"
      @confirm-close-terminal="confirmCloseTerminal"
      @confirm-lock-terminal="confirmLockTerminal"
    />
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted } from 'vue'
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
import { useWorkspaceApt } from '../utils/useWorkspaceApt'
import { useWorkspaceActions } from '../utils/useWorkspaceActions'
import { useWorkspaceConsole } from '../utils/useWorkspaceConsole'

const props = defineProps({
  isOpen: Boolean,
  isMinimized: Boolean,
  serverId: Number,
  initialFloatingTool: { type: String, default: '' },
  fleetServers: { type: Array, default: () => [] },
  assetsList: { type: Array, default: () => [] },
  currentUser: { type: Object, default: null }
})

const emit = defineEmits(['close', 'minimize', 'switch-server', 'open-terminal', 'server-updated', 'refresh-problems'])
const { t } = useI18n()

const currentServerId = ref(props.serverId)
const isMaximized = ref(false)
const showHostDropdown = ref(false)
const hostSearchQuery = ref('')
const actionBusy = ref(false)
const activeSubTab = ref('overview')
const initialLogSource = ref('')
const showGuardrailModal = ref(false)
const guardrailAction = ref('reboot')
const showMaintenanceModal = ref(false)

const {
  loading, server, servicesList, monitoredServicesList, processesList, portsList,
  accountsList, groupsList, serverProblems, firewallData, cronData, packagesList,
  sslCertsList, logsList, availableLogsList, fimPathsList, fimEventsList,
  userPerms, activeSSHSessions, subTabs, allAssets, filteredHosts, loadServerData
} = useWorkspaceState({ props, currentServerId, hostSearchQuery, t })

const {
  isTerminalOpen, showTerminalUnlockModal, showTerminalCloseModal, showTerminalLockModal,
  workspaceTerminalRef, userHasTotp, terminalLeaseSeconds, showFileManagerModal, showFileManagerUnlockModal,
  stopLeaseCountdown, openTerminalModal, onTerminalUnlocked,
  confirmCloseTerminal, confirmLockTerminal, openFileManagerModal
} = useWorkspaceConsole({ currentServerId, server, t })

const {
  aptRunnerOpen, aptRunnerMinimized, aptTaskRunning, aptTaskId, aptTaskUnit, aptTaskDetail,
  aptTaskStartedAt, refreshingPackages, pkgLogTarget, aptTaskLabel, aptElapsedFormatted,
  stopAptBgPoll, checkActiveAptTask, startAptTask, triggerOSUpdate, triggerOSUpgrade,
  openPackageLogs, refreshPackagesOnDemand, triggerClearPackageCache, triggerPackageUpgrade, onAptTaskCompleted
} = useWorkspaceApt({ currentServerId, server, userPerms, isServerOnline, packagesList, loadServerData: () => loadServerData(checkActiveAptTask), emit })

const refreshData = () => loadServerData(checkActiveAptTask)

const {
  handleServiceAction, handleMonitoredUpdated, handleMonitorPort, handleFirewallPort,
  handleGenericAction, handleFimAck, handleFimUnack, handleFimAckAll, handleUserAction,
  killProcess, terminateSSHSession, terminateSSHSessionFromProblem, handleWorkspaceProblemAck
} = useWorkspaceActions({ props, currentServerId, actionBusy, loadServerData: refreshData, emit, t })

watch(subTabs, (available) => { if (!available.some(tb => tb.id === activeSubTab.value)) activeSubTab.value = 'overview' })
watch(() => props.serverId, (newId) => { if (newId) { currentServerId.value = newId; refreshData() } })
watch(currentServerId, (newId) => { if (newId) refreshData() })
watch(() => props.initialFloatingTool, (tool) => {
  if (tool === 'terminal') openTerminalModal()
  else if (tool === 'files') openFileManagerModal()
  else if (tool === 'maintenance') showMaintenanceModal.value = true
  else if (tool && ['overview', 'problems', 'services', 'ports', 'processes', 'firewall', 'accounts', 'cron', 'fim', 'packages', 'ssl', 'logs'].includes(tool)) activeSubTab.value = tool
}, { immediate: true })

function handleClose() { if (isTerminalOpen.value) { showTerminalCloseModal.value = true; return } emit('close') }
function selectHost(sid) {
  showHostDropdown.value = false
  if (isTerminalOpen.value) workspaceTerminalRef.value?.closeSession()
  currentServerId.value = sid; isTerminalOpen.value = false; stopLeaseCountdown(); emit('switch-server', sid)
}
function navigateHost(dir) {
  if (!allAssets.value?.length) return
  const idx = allAssets.value.findIndex((s) => s.id === currentServerId.value)
  if (idx === -1) return
  const next = allAssets.value[(idx + dir + allAssets.value.length) % allAssets.value.length]
  if (next) selectHost(next.id)
}
function openGuardrailConfirm(action) { if (isServerOnline(server.value)) { guardrailAction.value = action; showGuardrailModal.value = true } }
function onMaintenanceUpdated(data) {
  if (!server.value) return
  server.value.is_maintenance = data.is_maintenance ? 1 : 0
  server.value.maintenance_until = data.maintenance_until
  server.value.maintenance_reason = data.maintenance_reason
  emit('server-updated', server.value)
}
function handleKeyDown(e) {
  if (!props.isOpen || props.isMinimized) return
  if (e.key === 'Escape') {
    if (showHostDropdown.value) { showHostDropdown.value = false; return }
    for (const m of [showTerminalLockModal, showTerminalCloseModal, showFileManagerUnlockModal, showTerminalUnlockModal, showGuardrailModal, showMaintenanceModal]) {
      if (m.value) { m.value = false; return }
    }
    if (!showFileManagerModal.value) handleClose()
    return
  }
  const tag = (e.target?.tagName || '').toUpperCase()
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag) || e.target?.isContentEditable || e.target?.closest?.('.xterm')) return
  if (e.key === '[') navigateHost(-1)
  else if (e.key === ']') navigateHost(1)
}

onMounted(() => { window.addEventListener('keydown', handleKeyDown); if (props.serverId) refreshData() })
onUnmounted(() => { window.removeEventListener('keydown', handleKeyDown); stopLeaseCountdown(); stopAptBgPoll() })
</script>
