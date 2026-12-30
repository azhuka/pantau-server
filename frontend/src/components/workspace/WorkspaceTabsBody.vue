<template>
  <div>
    <WorkspaceOverviewTab
      v-if="activeSubTab === 'overview'"
      :server="server"
      :processes-count="processesList.length"
      :is-viewer="isViewer"
      :can-edit-notes="Boolean(currentUser?.is_master_admin || permissions.can_manage_servers || permissions.can_server_control)"
      @note-updated="$emit('refresh')"
    />
    <WorkspaceProblemsTab
      v-else-if="activeSubTab === 'problems'"
      :server-id="serverId"
      :problems="serverProblems"
      :current-user="currentUser"
      @terminate-ssh-problem="$emit('terminate-ssh-problem', $event)"
      @ack-problem="$emit('ack-problem', $event)"
      @switch-tab="$emit('update:activeSubTab', $event)"
      @refresh="$emit('refresh-problems')"
    />
    <WorkspaceServicesTab
      v-else-if="activeSubTab === 'services'"
      :server-id="serverId"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      :can-manage="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || permissions.can_services)"
      :services="servicesList"
      :monitored-services="monitoredServicesList"
      :available-logs="availableLogsList"
      @service-action="$emit('service-action', $event)"
      @refresh="$emit('refresh')"
      @monitored-updated="$emit('monitored-updated', $event)"
      @open-logs-tab="src => $emit('open-logs-tab', src)"
    />
    <WorkspacePortsTab
      v-else-if="activeSubTab === 'ports'"
      :ports="portsList"
      :monitored-services="monitoredServicesList"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      :can-services="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || permissions.can_services)"
      :can-processes="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || permissions.can_processes)"
      :can-firewall="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || permissions.can_firewall)"
      @monitor-port="$emit('monitor-port', $event)"
      @kill-process="$emit('kill-process', $event)"
      @firewall-port="$emit('firewall-port', $event)"
    />
    <WorkspaceProcessesTab
      v-else-if="activeSubTab === 'processes'"
      :processes="processesList"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      @kill-process="$emit('kill-process', $event)"
      @refresh="$emit('refresh')"
    />
    <WorkspaceFirewallTab
      v-else-if="activeSubTab === 'firewall'"
      :firewall-data="firewallData"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      :busy="actionBusy"
      @firewall-action="$emit('generic-action', $event)"
    />
    <WorkspaceAccountsTab
      v-else-if="activeSubTab === 'accounts'"
      :server-id="serverId"
      :active-s-s-h-sessions="activeSshSessions"
      :accounts-list="accountsList"
      :groups-list="groupsList"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      @terminate-ssh="$emit('terminate-ssh', $event)"
      @user-action="$emit('user-action', $event)"
    />
    <WorkspaceCronTab
      v-else-if="activeSubTab === 'cron'"
      :cron-data="cronData"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      @cron-action="$emit('generic-action', $event)"
    />
    <WorkspaceFimTab
      v-else-if="activeSubTab === 'fim'"
      :fim-paths="fimPathsList"
      :fim-events="fimEventsList"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      @fim-action="$emit('generic-action', $event)"
      @fim-ack="$emit('fim-ack', $event)"
      @fim-unack="$emit('fim-unack', $event)"
      @fim-ack-all="$emit('fim-ack-all')"
    />
    <WorkspacePackagesTab
      v-else-if="activeSubTab === 'packages'"
      :server="server"
      :packages-list="packagesList"
      :can-apt="permissions.can_apt"
      :is-viewer="isViewer"
      :is-online="isOnline"
      :apt-task-running="aptTaskRunning"
      :refreshing="refreshingPackages"
      @upgrade-package="$emit('upgrade-package', $event)"
      @upgrade-all="$emit('upgrade-all')"
      @refresh-packages="$emit('refresh-packages')"
      @clear-cache="$emit('clear-cache', $event)"
      @view-logs="$emit('view-logs', $event)"
    />
    <WorkspaceSslTab
      v-else-if="activeSubTab === 'ssl'"
      :ssl-certs-list="sslCertsList"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      @ssl-action="$emit('generic-action', $event)"
    />
    <WorkspaceSecurityScanTab
      v-else-if="activeSubTab === 'security_scan'"
      :server-id="serverId"
      :security-scan-data="securityScanData"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      @refresh="$emit('refresh-problems')"
      @open-file-manager="path => $emit('open-file-manager', path)"
    />
    <WorkspaceLogsTab
      v-else-if="activeSubTab === 'logs'"
      :server-id="serverId"
      :server-online="Boolean(server?.is_online)"
      :is-viewer="isViewer"
      :logs-list="logsList"
      :available-logs="availableLogsList"
      :initial-source="initialLogSource"
    />
    <WorkspaceSettingsTab
      v-else-if="activeSubTab === 'settings'"
      :server="server"
      :current-user="currentUser"
      :permissions="permissions"
      @refresh="$emit('refresh')"
      @delete-server="$emit('delete-server')"
      @open-report="$emit('open-report')"
    />
  </div>
</template>

<script setup>
import { computed, defineAsyncComponent } from 'vue'
import { isViewerUser } from '../../utils/formatters'
import WorkspaceOverviewTab from './tabs/WorkspaceOverviewTab.vue'
const WorkspaceProblemsTab = defineAsyncComponent(() => import('./tabs/WorkspaceProblemsTab.vue'))
const WorkspaceServicesTab = defineAsyncComponent(() => import('./tabs/WorkspaceServicesTab.vue'))
const WorkspacePortsTab = defineAsyncComponent(() => import('./tabs/WorkspacePortsTab.vue'))
const WorkspaceProcessesTab = defineAsyncComponent(() => import('./tabs/WorkspaceProcessesTab.vue'))
const WorkspaceFirewallTab = defineAsyncComponent(() => import('./tabs/WorkspaceFirewallTab.vue'))
const WorkspaceAccountsTab = defineAsyncComponent(() => import('./tabs/WorkspaceAccountsTab.vue'))
const WorkspaceCronTab = defineAsyncComponent(() => import('./tabs/WorkspaceCronTab.vue'))
const WorkspaceFimTab = defineAsyncComponent(() => import('./tabs/WorkspaceFimTab.vue'))
const WorkspacePackagesTab = defineAsyncComponent(() => import('./tabs/WorkspacePackagesTab.vue'))
const WorkspaceSslTab = defineAsyncComponent(() => import('./tabs/WorkspaceSslTab.vue'))
const WorkspaceSecurityScanTab = defineAsyncComponent(() => import('./tabs/WorkspaceSecurityScanTab.vue'))
const WorkspaceLogsTab = defineAsyncComponent(() => import('./tabs/WorkspaceLogsTab.vue'))
const WorkspaceSettingsTab = defineAsyncComponent(() => import('./tabs/WorkspaceSettingsTab.vue'))

const props = defineProps({
  activeSubTab: { type: String, default: 'overview' },
  serverId: { type: Number, default: null },
  server: { type: Object, default: null },
  currentUser: { type: Object, default: null },
  permissions: { type: Object, default: () => ({}) },
  isOnline: { type: Boolean, default: false },
  actionBusy: { type: Boolean, default: false },
  aptTaskRunning: { type: Boolean, default: false },
  refreshingPackages: { type: Boolean, default: false },
  initialLogSource: { type: String, default: '' },
  serverProblems: { type: Array, default: () => [] },
  servicesList: { type: Array, default: () => [] },
  monitoredServicesList: { type: Array, default: () => [] },
  availableLogsList: { type: Array, default: () => [] },
  portsList: { type: Array, default: () => [] },
  processesList: { type: Array, default: () => [] },
  firewallData: { type: Object, default: () => ({ status: 'unknown', rules: [] }) },
  activeSshSessions: { type: Array, default: () => [] },
  accountsList: { type: Array, default: () => [] },
  groupsList: { type: Array, default: () => [] },
  cronData: { type: Object, default: () => ({ jobs: [] }) },
  fimPathsList: { type: Array, default: () => [] },
  fimEventsList: { type: Array, default: () => [] },
  packagesList: { type: Array, default: () => [] },
  sslCertsList: { type: Array, default: () => [] },
  securityScanData: { type: Object, default: () => ({ host_posture: {}, ignored_checks: [] }) },
  logsList: { type: Array, default: () => [] }
})

const isViewer = computed(() => isViewerUser(props.currentUser))

defineEmits([
  'refresh', 'refresh-problems', 'update:activeSubTab', 'terminate-ssh-problem', 'ack-problem',
  'service-action', 'monitored-updated', 'open-logs-tab', 'monitor-port', 'kill-process',
  'firewall-port', 'generic-action', 'terminate-ssh', 'user-action', 'fim-ack', 'fim-unack',
  'fim-ack-all', 'upgrade-package', 'upgrade-all', 'refresh-packages', 'clear-cache', 'view-logs', 'open-file-manager', 'delete-server', 'open-report'
])
</script>
