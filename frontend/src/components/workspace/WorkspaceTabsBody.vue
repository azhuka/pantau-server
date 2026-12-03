<template>
  <div>
    <WorkspaceOverviewTab
      v-if="activeSubTab === 'overview'"
      :server="server"
      :processes-count="processesList.length"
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
      :is-viewer="currentUser?.role === 'viewer'"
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
      :is-viewer="currentUser?.role === 'viewer'"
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
      :is-viewer="currentUser?.role === 'viewer'"
      @kill-process="$emit('kill-process', $event)"
      @refresh="$emit('refresh')"
    />
    <WorkspaceFirewallTab
      v-else-if="activeSubTab === 'firewall'"
      :firewall-data="firewallData"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="currentUser?.role === 'viewer'"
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
      :is-viewer="currentUser?.role === 'viewer'"
      @terminate-ssh="$emit('terminate-ssh', $event)"
      @user-action="$emit('user-action', $event)"
    />
    <WorkspaceCronTab
      v-else-if="activeSubTab === 'cron'"
      :cron-data="cronData"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="currentUser?.role === 'viewer'"
      @cron-action="$emit('generic-action', $event)"
    />
    <WorkspaceFimTab
      v-else-if="activeSubTab === 'fim'"
      :fim-paths="fimPathsList"
      :fim-events="fimEventsList"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="currentUser?.role === 'viewer'"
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
      :is-viewer="currentUser?.role === 'viewer'"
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
      :is-viewer="currentUser?.role === 'viewer'"
      @ssl-action="$emit('generic-action', $event)"
    />
    <WorkspaceSitesTab
      v-else-if="activeSubTab === 'sites'"
      :server-id="serverId"
      :server="server"
      :is-online="Boolean(server?.is_online)"
      :is-viewer="currentUser?.role === 'viewer'"
      :can-manage-sites="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || permissions.can_manage_sites)"
      :can-manage-db="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || permissions.can_manage_databases)"
      @open-file-manager="$emit('open-file-manager', $event)"
    />
    <WorkspaceLogsTab
      v-else-if="activeSubTab === 'logs'"
      :server-id="serverId"
      :server-online="Boolean(server?.is_online)"
      :logs-list="logsList"
      :available-logs="availableLogsList"
      :initial-source="initialLogSource"
    />
  </div>
</template>

<script setup>
import WorkspaceOverviewTab from './tabs/WorkspaceOverviewTab.vue'
import WorkspaceProblemsTab from './tabs/WorkspaceProblemsTab.vue'
import WorkspaceServicesTab from './tabs/WorkspaceServicesTab.vue'
import WorkspacePortsTab from './tabs/WorkspacePortsTab.vue'
import WorkspaceProcessesTab from './tabs/WorkspaceProcessesTab.vue'
import WorkspaceFirewallTab from './tabs/WorkspaceFirewallTab.vue'
import WorkspaceAccountsTab from './tabs/WorkspaceAccountsTab.vue'
import WorkspaceCronTab from './tabs/WorkspaceCronTab.vue'
import WorkspaceFimTab from './tabs/WorkspaceFimTab.vue'
import WorkspacePackagesTab from './tabs/WorkspacePackagesTab.vue'
import WorkspaceSslTab from './tabs/WorkspaceSslTab.vue'
import WorkspaceSitesTab from './tabs/WorkspaceSitesTab.vue'
import WorkspaceLogsTab from './tabs/WorkspaceLogsTab.vue'

defineProps({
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
  logsList: { type: Array, default: () => [] }
})

defineEmits([
  'refresh', 'refresh-problems', 'update:activeSubTab', 'terminate-ssh-problem', 'ack-problem',
  'service-action', 'monitored-updated', 'open-logs-tab', 'monitor-port', 'kill-process',
  'firewall-port', 'generic-action', 'terminate-ssh', 'user-action', 'fim-ack', 'fim-unack',
  'fim-ack-all', 'upgrade-package', 'upgrade-all', 'refresh-packages', 'clear-cache', 'view-logs', 'open-file-manager'
])
</script>
