<template>
  <!-- Floating Workspace Modal Backdrop -->
  <div
    v-if="isOpen"
    v-show="!isMinimized"
    class="fixed inset-0 z-50 bg-black/75 backdrop-blur-[4px] flex items-center justify-center p-2 sm:p-4 transition-all duration-200"
  >
    <!-- Modal Window Card (Tactical Cyber Command Deck) -->
    <div
      id="server-workspace-modal"
      :class="[
        'hud-tactical-card shadow-2xl flex flex-col transition-all duration-200 overflow-hidden relative',
        isMaximized
          ? 'fixed inset-0 w-screen h-screen rounded-none z-50'
          : 'w-[92vw] max-w-[1600px] h-[90vh] min-h-[min(620px,90vh)] rounded-xl'
      ]"
    >
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>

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
        @toggle-maximize="toggleMaximize"
        @open-maintenance="openMaintenanceModal"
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
        @open-maintenance="openMaintenanceModal"
        @os-update="triggerOSUpdate"
        @os-upgrade="triggerOSUpgrade"
        @guardrail-confirm="openGuardrailConfirm"
      />

      <!-- 2.5 INTEGRATED WEB TERMINAL PANEL (Terintegrasi, Persis Seperti Blueprint Asli) -->
      <div v-if="isTerminalOpen && server" class="px-4 bg-[#080d1a] border-b border-cyan-500/20">
        <ServerWorkspaceTerminal
          ref="workspaceTerminalRef"
          :server="server"
          :lease-seconds="terminalLeaseSeconds"
          @request-close="showTerminalCloseModal = true"
          @request-lock="showTerminalLockModal = true"
        />
      </div>

      <!-- 2.6 DOCKED OS PACKAGE RUNNER TERMINAL (Modal when detached, attached inside Asset Details when minimized) -->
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

      <!-- Active Background OS Package Task Banner -->
      <div
        v-if="aptTaskRunning && !aptRunnerOpen"
        class="bg-cyan-950/70 border-b border-cyan-500/50 px-4 py-2 flex items-center justify-between gap-3 text-xs font-mono shrink-0"
      >
        <div class="flex items-center gap-2 text-cyan-200 min-w-0">
          <svg class="w-3.5 h-3.5 text-cyan-400 animate-spin shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>
          </svg>
          <span class="truncate">{{ aptTaskLabel }} is running in the background...</span>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <span class="px-2 py-0.5 rounded bg-gray-900/90 border border-cyan-800/60 text-cyan-300 text-[11px] tabular-nums">
            {{ aptElapsedFormatted }}
          </span>
          <button
            type="button"
            @click="aptRunnerOpen = true"
            class="px-2.5 py-1 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold text-[11px] cursor-pointer transition"
          >
            View Output
          </button>
        </div>
      </div>

      <!-- APT Upgradable Summary Banner -->
      <div
        v-if="server && (server.apt_upgradable || 0) > 0 && !aptTaskRunning"
        class="bg-amber-950/35 border-b border-amber-500/30 px-4 py-1.5 flex items-center justify-between gap-3 text-xs font-mono shrink-0"
      >
        <div class="flex items-center gap-2 text-amber-200 min-w-0">
          <svg class="w-3.5 h-3.5 text-amber-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="m16.5 9.4-9-5.19M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>
          </svg>
          <span class="truncate">{{ server.apt_upgradable }} OS package(s) upgradable on {{ server.hostname }}</span>
        </div>
        <button
          type="button"
          @click="activeSubTab = 'packages'"
          class="px-2.5 py-0.5 rounded bg-amber-900/60 hover:bg-amber-800/80 border border-amber-500/40 text-amber-200 font-bold text-[11px] cursor-pointer transition shrink-0"
        >
          View Packages
        </button>
      </div>

      <!-- 3. SUB-TABS NAVIGATION BAR (Tab Taktis Ramping) -->
      <div class="bg-[#070b16] border-b border-cyan-500/20 px-4 flex items-center gap-1 overflow-x-auto shrink-0 select-none py-1.5 font-mono text-xs">
        <button
          v-for="tab in subTabs"
          :key="tab.id"
          @click="activeSubTab = tab.id"
          class="px-2.5 py-1.5 rounded text-xs font-semibold transition cursor-pointer flex items-center gap-1.5 whitespace-nowrap border"
          :class="[
            activeSubTab === tab.id
              ? 'bg-cyan-950/80 text-cyan-300 border-cyan-500/60 shadow-[0_0_8px_rgba(56,189,248,0.2)] font-bold'
              : 'text-gray-400 hover:text-gray-100 hover:bg-gray-800/40 border-transparent'
          ]"
        >
          <!-- Tab Icon SVG -->
          <svg v-if="tab.id === 'overview'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
          <svg v-else-if="tab.id === 'problems'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
          <svg v-else-if="tab.id === 'services'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
          <svg v-else-if="tab.id === 'ports'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>
          <svg v-else-if="tab.id === 'processes'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2"/><path d="m9 12 2 2 4-4"/></svg>
          <svg v-else-if="tab.id === 'firewall'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
          <svg v-else-if="tab.id === 'accounts'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
          <svg v-else-if="tab.id === 'cron'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
          <svg v-else-if="tab.id === 'fim'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <svg v-else-if="tab.id === 'packages'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m16.5 9.4-9-5.19M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>
          <svg v-else-if="tab.id === 'ssl'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
          <svg v-else-if="tab.id === 'logs'" class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
          <span>{{ tab.label }}</span>
        </button>
      </div>

      <!-- 3. MODAL CONTENT BODY -->
      <div class="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
        <!-- Loading State -->
        <div v-if="loading && !server" class="py-24 text-center text-gray-400 text-xs font-mono">
          <div class="mb-3 flex justify-center">
            <svg class="w-8 h-8 animate-spin text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
              <path d="M3 3v5h5"/>
              <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/>
              <path d="M16 21h5v-5"/>
            </svg>
          </div>
          <div>{{ t('ws_loading_telemetry') }}</div>
        </div>

        <template v-else-if="server">
          <WorkspaceOverviewTab
            v-if="activeSubTab === 'overview'"
            :server="server"
            :processes-count="processesList.length"
            :can-edit-notes="Boolean(currentUser?.is_master_admin || userPerms.can_manage_servers || userPerms.can_server_control)"
            @note-updated="loadServerData()"
          />
          <WorkspaceProblemsTab
            v-else-if="activeSubTab === 'problems'"
            :server-id="currentServerId"
            :problems="serverProblems"
            :current-user="currentUser"
            @terminate-ssh-problem="terminateSSHSessionFromProblem"
            @ack-problem="handleWorkspaceProblemAck"
            @switch-tab="activeSubTab = $event"
            @refresh="loadServerData(); emit('refresh-problems')"
          />
          <WorkspaceServicesTab
            v-else-if="activeSubTab === 'services'"
            :server-id="currentServerId"
            :is-online="Boolean(server?.is_online)"
            :is-viewer="currentUser?.role === 'viewer'"
            :can-manage="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || userPerms.can_services)"
            :services="servicesList"
            :monitored-services="monitoredServicesList"
            :available-logs="availableLogsList"
            @service-action="handleServiceAction"
            @refresh="loadServerData()"
            @monitored-updated="handleMonitoredUpdated"
            @open-logs-tab="src => { initialLogSource = src; activeSubTab = 'logs' }"
          />
          <WorkspacePortsTab
            v-else-if="activeSubTab === 'ports'"
            :ports="portsList"
            :monitored-services="monitoredServicesList"
            :is-online="Boolean(server?.is_online)"
            :is-viewer="currentUser?.role === 'viewer'"
            :can-services="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || userPerms.can_services)"
            :can-processes="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || userPerms.can_processes)"
            :can-firewall="Boolean(currentUser?.is_master_admin || currentUser?.role === 'operator_utama' || userPerms.can_firewall)"
            @monitor-port="handleMonitorPort"
            @kill-process="killProcess"
            @firewall-port="handleFirewallPort"
          />
          <WorkspaceProcessesTab
            v-else-if="activeSubTab === 'processes'"
            :processes="processesList"
            :is-online="Boolean(server?.is_online)"
            :is-viewer="currentUser?.role === 'viewer'"
            @kill-process="killProcess"
            @refresh="loadServerData()"
          />
          <WorkspaceFirewallTab
            v-else-if="activeSubTab === 'firewall'"
            :firewall-data="firewallData"
            :is-online="Boolean(server?.is_online)"
            :is-viewer="currentUser?.role === 'viewer'"
            :busy="actionBusy"
            @firewall-action="handleGenericAction"
          />
          <WorkspaceAccountsTab
            v-else-if="activeSubTab === 'accounts'"
            :server-id="currentServerId"
            :active-s-s-h-sessions="activeSSHSessions"
            :accounts-list="accountsList"
            :groups-list="groupsList"
            :is-online="Boolean(server?.is_online)"
            :is-viewer="currentUser?.role === 'viewer'"
            @terminate-ssh="terminateSSHSession"
            @user-action="handleUserAction"
          />
          <WorkspaceCronTab
            v-else-if="activeSubTab === 'cron'"
            :cron-data="cronData"
            :is-online="Boolean(server?.is_online)"
            :is-viewer="currentUser?.role === 'viewer'"
            @cron-action="handleGenericAction"
          />
          <WorkspaceFimTab
            v-else-if="activeSubTab === 'fim'"
            :fim-paths="fimPathsList"
            :fim-events="fimEventsList"
            :is-online="Boolean(server?.is_online)"
            :is-viewer="currentUser?.role === 'viewer'"
            @fim-action="handleGenericAction"
            @fim-ack="handleFimAck"
            @fim-unack="handleFimUnack"
            @fim-ack-all="handleFimAckAll"
          />
          <WorkspacePackagesTab
            v-else-if="activeSubTab === 'packages'"
            :server="server"
            :packages-list="packagesList"
            :can-apt="userPerms.can_apt"
            :is-viewer="currentUser?.role === 'viewer'"
            :is-online="isServerOnline(server)"
            :apt-task-running="aptTaskRunning"
            :refreshing="refreshingPackages"
            @upgrade-package="triggerPackageUpgrade"
            @upgrade-all="triggerOSUpgrade"
            @refresh-packages="refreshPackagesOnDemand"
            @clear-cache="triggerClearPackageCache"
            @view-logs="openPackageLogs"
          />
          <WorkspaceSslTab
            v-else-if="activeSubTab === 'ssl'"
            :ssl-certs-list="sslCertsList"
            :is-online="Boolean(server?.is_online)"
            :is-viewer="currentUser?.role === 'viewer'"
            @ssl-action="handleGenericAction"
          />
          <WorkspaceLogsTab
            v-else-if="activeSubTab === 'logs'"
            :server-id="currentServerId"
            :server-online="Boolean(server?.is_online)"
            :logs-list="logsList"
            :available-logs="availableLogsList"
            :initial-source="initialLogSource"
          />
        </template>
      </div>

      <!-- 4. MODAL FOOTER BAR -->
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

    <!-- GUARDRAIL CONFIRMATION MODAL (Reboot & Power Off) -->
    <WorkspaceGuardrailModal
      :is-open="showGuardrailModal"
      :action="guardrailAction"
      :server="server"
      :require-totp="Boolean(currentUser?.totp_enabled || userHasTotp)"
      @close="showGuardrailModal = false"
      @executed="loadServerData()"
    />

    <!-- DEDICATED FLOATING REMOTE FILE MANAGER MODAL -->
    <RemoteFileManagerModal
      :open="showFileManagerModal"
      :server="server || { id: currentServerId, hostname: server?.hostname || 'Server', ip_address: server?.ip_address }"
      @close="showFileManagerModal = false"
      @open-terminal="handleTerminalFromFm"
    />

    <!-- MODAL MODE PEMELIHARAAN -->
    <WorkspaceMaintenanceModal
      :is-open="showMaintenanceModal"
      :server="server"
      @close="showMaintenanceModal = false"
      @updated="onMaintenanceUpdated"
    />

    <!-- Terminal / File Manager Unlock (Step-Up Auth) Modal -->
    <TerminalUnlockModal
      :is-open="showTerminalUnlockModal"
      :server="server"
      :user-has-totp="userHasTotp"
      @close="showTerminalUnlockModal = false"
      @unlocked="onTerminalUnlocked"
    />
    <TerminalUnlockModal
      :is-open="showFileManagerUnlockModal"
      mode="file_manager"
      :server="server"
      :user-has-totp="userHasTotp"
      @close="showFileManagerUnlockModal = false"
      @unlocked="onFileManagerUnlocked"
    />

    <!-- Terminal Close Confirm Modal -->
    <TerminalCloseConfirmModal
      :is-open="showTerminalCloseModal"
      @close="showTerminalCloseModal = false"
      @confirm="confirmCloseTerminal"
    />

    <!-- Terminal Lock Confirm Modal -->
    <TerminalLockConfirmModal
      :is-open="showTerminalLockModal"
      :server="server"
      @close="showTerminalLockModal = false"
      @confirm="confirmLockTerminal"
    />

    <!-- Package History Logs Modal -->
    <PackageLogsModal
      :server-id="currentServerId"
      :pkg-name="pkgLogTarget"
      :is-online="isServerOnline(server)"
      @close="pkgLogTarget = ''"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../i18n'
import { formatBytes, formatUptime, isServerOnline } from '../utils/formatters'
import { useToast, confirmAction } from '../utils/useToast'
import RemoteFileManagerModal from './workspace/RemoteFileManagerModal.vue'
import WorkspaceGuardrailModal from './workspace/WorkspaceGuardrailModal.vue'
import WorkspaceMaintenanceModal from './workspace/WorkspaceMaintenanceModal.vue'
import AptTaskRunnerModal from './workspace/AptTaskRunnerModal.vue'
import PackageLogsModal from './workspace/tabs/PackageLogsModal.vue'
import WorkspaceTitlebar from './workspace/WorkspaceTitlebar.vue'
import WorkspaceCommandDeck from './workspace/WorkspaceCommandDeck.vue'
import WorkspaceOverviewTab from './workspace/tabs/WorkspaceOverviewTab.vue'
import WorkspaceProblemsTab from './workspace/tabs/WorkspaceProblemsTab.vue'
import WorkspaceServicesTab from './workspace/tabs/WorkspaceServicesTab.vue'
import WorkspacePortsTab from './workspace/tabs/WorkspacePortsTab.vue'
import WorkspaceProcessesTab from './workspace/tabs/WorkspaceProcessesTab.vue'
import WorkspaceFirewallTab from './workspace/tabs/WorkspaceFirewallTab.vue'
import WorkspaceAccountsTab from './workspace/tabs/WorkspaceAccountsTab.vue'
import WorkspaceCronTab from './workspace/tabs/WorkspaceCronTab.vue'
import WorkspaceFimTab from './workspace/tabs/WorkspaceFimTab.vue'
import WorkspacePackagesTab from './workspace/tabs/WorkspacePackagesTab.vue'
import WorkspaceSslTab from './workspace/tabs/WorkspaceSslTab.vue'
import WorkspaceLogsTab from './workspace/tabs/WorkspaceLogsTab.vue'
import ServerWorkspaceTerminal from './terminal/ServerWorkspaceTerminal.vue'
import TerminalUnlockModal from './terminal/TerminalUnlockModal.vue'
import TerminalCloseConfirmModal from './terminal/TerminalCloseConfirmModal.vue'
import TerminalLockConfirmModal from './terminal/TerminalLockConfirmModal.vue'

const props = defineProps({
  serverId: Number,
  isOpen: Boolean,
  isMinimized: Boolean,
  initialFloatingTool: String,
  assetsList: {
    type: Array,
    default: () => []
  },
  currentUser: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['close', 'minimize', 'switch-server', 'open-terminal', 'server-updated', 'refresh-problems'])

const { t } = useI18n()
const toast = useToast()

const currentServerId = ref(props.serverId)
const isMaximized = ref(false)
const showHostDropdown = ref(false)
const hostSearchQuery = ref('')

const loading = ref(false)
const actionBusy = ref(false)
const server = ref(null)
const activeSubTab = ref('overview')
const initialLogSource = ref('')

const showGuardrailModal = ref(false)
const guardrailAction = ref('reboot') // 'reboot' or 'poweroff'

// Integrated Terminal State (Matches original blueprint)
const isTerminalOpen = ref(false)
const showTerminalUnlockModal = ref(false)
const showTerminalCloseModal = ref(false)
const showTerminalLockModal = ref(false)
const workspaceTerminalRef = ref(null)
const userHasTotp = ref(false)
const terminalLeaseSeconds = ref(0)
let terminalLeaseTimer = null

async function openTerminalModal() {
  if (!server.value || !currentServerId.value) return

  if (isTerminalOpen.value) {
    showTerminalCloseModal.value = true
    return
  }

  try {
    const token = localStorage.getItem('pantau_token') || ''
    const headers = token ? { Authorization: `Bearer ${token}` } : {}
    const res = await fetch(`/api/servers/${currentServerId.value}/terminal/status`, { headers })
    const data = await res.json().catch(() => ({}))

    if (!res.ok) {
      toast.error(data.detail || 'Failed to check terminal status')
      return
    }

    if (!data.allow_web_terminal) {
      toast.warning(t('term_disabled_msg') || 'Web Terminal is disabled for this asset.')
      return
    }
    if (!data.can_terminal) {
      toast.error(t('term_no_permission_msg') || 'Access denied: Web Terminal permission is required.')
      return
    }

    if (data.is_unlocked && data.remaining_seconds > 0) {
      isTerminalOpen.value = true
      startLeaseCountdown(data.remaining_seconds)
    } else {
      userHasTotp.value = Boolean(data.user_has_totp)
      showTerminalUnlockModal.value = true
    }
  } catch (err) {
    toast.error('Failed to initialize terminal session: ' + (err.message || 'Error'))
  }
}

function onTerminalUnlocked(payload) {
  isTerminalOpen.value = true
  startLeaseCountdown(payload?.remaining_seconds || 900)
}

function confirmCloseTerminal() {
  // Detach terminal UI view only; keep backend PTY session & running processes alive until explicitly locked
  showTerminalCloseModal.value = false
  isTerminalOpen.value = false
}

async function confirmLockTerminal() {
  showTerminalLockModal.value = false
  try {
    const token = localStorage.getItem('pantau_token') || ''
    const headers = {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    }
    await fetch(`/api/servers/${currentServerId.value}/terminal/lock`, {
      method: 'POST',
      headers
    })
  } catch (err) {
    console.error('Failed to lock terminal:', err)
  }
  isTerminalOpen.value = false
  stopLeaseCountdown()
}

function startLeaseCountdown(seconds) {
  stopLeaseCountdown()
  terminalLeaseSeconds.value = seconds
  terminalLeaseTimer = setInterval(() => {
    if (terminalLeaseSeconds.value > 0) {
      terminalLeaseSeconds.value -= 1
    } else {
      stopLeaseCountdown()
      isTerminalOpen.value = false
    }
  }, 1000)
}

function stopLeaseCountdown() {
  if (terminalLeaseTimer) {
    clearInterval(terminalLeaseTimer)
    terminalLeaseTimer = null
  }
}

// Dedicated Floating File Manager State
const showFileManagerModal = ref(false)
const showFileManagerUnlockModal = ref(false)

async function openFileManagerModal() {
  if (!server.value || !currentServerId.value) return
  try {
    const token = localStorage.getItem('pantau_token') || ''
    const headers = token ? { Authorization: `Bearer ${token}` } : {}
    const res = await fetch(`/api/servers/${currentServerId.value}/files/status`, { headers })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      toast.error(data.detail || 'Failed to check File Manager status')
      return
    }
    if (!data.can_file_manager) {
      toast.error('Access denied: File Manager permission (can_file_manager) is required.')
      return
    }
    if (data.is_unlocked && data.remaining_seconds > 0) {
      showFileManagerModal.value = true
    } else {
      userHasTotp.value = Boolean(data.user_has_totp)
      showFileManagerUnlockModal.value = true
    }
  } catch (err) {
    toast.error('Failed to initialize File Manager: ' + (err.message || 'Error'))
  }
}

function onFileManagerUnlocked() {
  showFileManagerModal.value = true
}

function handleTerminalFromFm(payload) {
  openTerminalModal()
}

const servicesList = ref([])
const monitoredServicesList = ref([])
const processesList = ref([])
const portsList = ref([])
const accountsList = ref([])
const groupsList = ref([])
const serverProblems = ref([])
const firewallData = ref({ status: 'unknown', rules: [] })
const cronData = ref({ jobs: [] })
const packagesList = ref([])
const sslCertsList = ref([])
const logsList = ref([])
const availableLogsList = ref([])
const fimPathsList = ref([])
const fimEventsList = ref([])

const serviceSearch = ref('')
const processSearch = ref('')

const userPerms = computed(() => {
  if (!props.currentUser) return {}
  if (props.currentUser.is_master_admin || props.currentUser.role === 'operator_utama') {
    return {
      can_terminal: true,
      can_server_control: true,
      can_manage_servers: true,
      can_services: true,
      can_processes: true,
      can_firewall: true,
      can_users_sys: true,
      can_cron: true,
      can_apt: true,
      can_ota: true,
      can_ssl: true,
      can_audit: true,
      can_file_manager: true
    }
  }
  return props.currentUser.permissions || {}
})

const canAccessTab = (tabId) => {
  if (!props.currentUser) return true
  if (props.currentUser.is_master_admin || props.currentUser.role === 'operator_utama') return true
  if (tabId === 'overview' || tabId === 'problems') return true
  if (tabId === 'services') return Boolean(userPerms.value.can_services || props.currentUser?.role === 'viewer')
  if (tabId === 'ports') return Boolean(userPerms.value.can_services || userPerms.value.can_processes || userPerms.value.can_firewall || props.currentUser?.role === 'viewer')
  if (tabId === 'processes') return Boolean(userPerms.value.can_processes)
  if (tabId === 'firewall') return Boolean(userPerms.value.can_firewall)
  if (tabId === 'accounts') return Boolean(userPerms.value.can_users_sys || props.currentUser?.role === 'viewer')
  if (tabId === 'cron') return Boolean(userPerms.value.can_cron || props.currentUser?.role === 'viewer')
  if (tabId === 'packages') return Boolean(userPerms.value.can_apt || props.currentUser?.role === 'viewer')
  if (tabId === 'ssl') return Boolean(userPerms.value.can_ssl || props.currentUser?.role === 'viewer')
  if (tabId === 'logs') return Boolean(userPerms.value.can_audit || userPerms.value.can_services || props.currentUser?.role === 'viewer')
  if (tabId === 'fim') return Boolean(userPerms.value.can_audit || props.currentUser?.role === 'viewer')
  return true
}

const activeSSHSessions = computed(() => {
  const result = []
  for (const acc of accountsList.value) {
    const user = acc.user || acc.name
    for (const s of acc.sessions || []) {
      const from = (s.from || '').trim()
      if (from && !from.startsWith(':') && !from.toLowerCase().startsWith('local')) {
        result.push({
          user,
          tty: s.tty || 'ssh',
          from,
          time: s.time,
        })
      }
    }
  }
  return result
})

const activeNonIgnoredProblemsCount = computed(() => serverProblems.value.filter(p => !p.resolved_at && !p.is_ignored).length)

const subTabs = computed(() => {
  const allTabs = [
    { id: 'overview', label: t('tab_perf') },
    { id: 'problems', label: t('tab_incidents') },
    { id: 'services', label: t('ws_tab_services') },
    { id: 'ports', label: t('ws_tab_ports') },
    { id: 'processes', label: t('tab_tasks') },
    { id: 'firewall', label: t('tab_firewall') },
    { id: 'accounts', label: t('tab_users_ssh') },
    { id: 'cron', label: t('tab_cron') },
    { id: 'fim', label: t('tab_fim') },
    { id: 'packages', label: t('tab_packages') },
    { id: 'ssl', label: t('tab_ssl') },
    { id: 'logs', label: t('tab_logs') },
  ]
  return allTabs.filter(tab => canAccessTab(tab.id))
})

watch(subTabs, (available) => {
  if (!available.some(t => t.id === activeSubTab.value)) {
    activeSubTab.value = 'overview'
  }
})

const allAssets = computed(() => props.assetsList?.length ? props.assetsList : props.fleetServers)

const filteredHosts = computed(() => {
  if (!hostSearchQuery.value) return allAssets.value
  const q = hostSearchQuery.value.toLowerCase()
  return allAssets.value.filter(
    (h) => h.hostname.toLowerCase().includes(q) || (h.ip_address || '').includes(q)
  )
})

const filteredServices = computed(() => {
  if (!serviceSearch.value) return servicesList.value
  const q = serviceSearch.value.toLowerCase()
  return servicesList.value.filter(
    (s) => (s.name || s.unit || '').toLowerCase().includes(q) || (s.description || '').toLowerCase().includes(q)
  )
})

const filteredProcesses = computed(() => {
  if (!processSearch.value) return processesList.value
  const q = processSearch.value.toLowerCase()
  return processesList.value.filter(
    (p) => String(p.pid).includes(q) || (p.cmd || p.command || '').toLowerCase().includes(q) || (p.user || '').toLowerCase().includes(q)
  )
})

watch(() => props.serverId, (newId) => {
  if (newId) {
    currentServerId.value = newId
    loadServerData()
  }
})

watch(() => props.initialFloatingTool, (tool) => {
  if (tool === 'terminal') {
    openTerminalModal()
  } else if (tool === 'files') {
    openFileManagerModal()
  } else if (tool === 'maintenance') {
    openMaintenanceModal()
  } else if (tool && ['overview', 'problems', 'services', 'ports', 'processes', 'firewall', 'accounts', 'cron', 'fim', 'packages', 'ssl', 'logs'].includes(tool)) {
    activeSubTab.value = tool
  }
}, { immediate: true })

watch(currentServerId, (newId) => {
  if (newId) {
    loadServerData()
  }
})

async function loadServerData() {
  if (!currentServerId.value) return
  loading.value = true
  const token = localStorage.getItem('pantau_token')
  const headers = { Authorization: `Bearer ${token}` }
  try {
    const res = await fetch(`/api/servers/${currentServerId.value}`, { headers })
    const data = await res.json()
    if (data.ok) {
      server.value = data.server
    }

    // Non-blocking parallel fetch: each tab populates immediately as its endpoint resolves
    const sid = currentServerId.value
    const fetchJson = (path) => fetch(`/api/servers/${sid}${path}`, { headers }).then(r => r.json()).catch(() => ({}))
    await Promise.allSettled([
      fetchJson('/services').then(d => { servicesList.value = d.services || []; monitoredServicesList.value = d.monitored_services || [] }),
      fetchJson('/processes').then(d => { processesList.value = d.processes || [] }),
      fetchJson('/ports').then(d => { portsList.value = d.ports || [] }),
      fetchJson('/accounts').then(d => { accountsList.value = d.accounts || []; groupsList.value = d.groups || [] }),
      fetchJson('/problems').then(d => { serverProblems.value = d.problems || [] }),
      fetchJson('/firewall').then(d => { firewallData.value = d.firewall || { status: 'unknown', rules: [] } }),
      fetchJson('/cron').then(d => { cronData.value = d.cron || { jobs: [] } }),
      fetchJson('/packages').then(d => { packagesList.value = d.packages || [] }),
      fetchJson('/ssl').then(d => { sslCertsList.value = d.certs || [] }),
      fetchJson('/logs').then(d => { logsList.value = d.logs || []; availableLogsList.value = d.available_logs || [] }),
      fetchJson('/fim').then(d => { fimPathsList.value = d.paths || []; fimEventsList.value = d.events || d.fim || [] }),
    ])
    checkActiveAptTask()
  } catch (err) {
    console.error('Error fetching server workspace data:', err)
  } finally {
    loading.value = false
  }
}

function refreshData() {
  loadServerData()
}

function toggleMaximize() {
  isMaximized.value = !isMaximized.value
}

function handleClose() {
  if (isTerminalOpen.value) {
    showTerminalCloseModal.value = true
    return
  }
  emit('close')
}

function handleBackdropClick() {
  if (isTerminalOpen.value) {
    showTerminalCloseModal.value = true
    return
  }
  emit('close')
}

function selectHost(sid) {
  showHostDropdown.value = false
  if (isTerminalOpen.value) {
    workspaceTerminalRef.value?.closeSession()
  }
  currentServerId.value = sid
  isTerminalOpen.value = false
  stopLeaseCountdown()
  emit('switch-server', sid)
}

function navigateHost(direction) {
  if (!allAssets.value || allAssets.value.length === 0) return
  const currentIndex = allAssets.value.findIndex((s) => s.id === currentServerId.value)
  if (currentIndex === -1) return
  let nextIndex = currentIndex + direction
  if (nextIndex < 0) nextIndex = allAssets.value.length - 1
  if (nextIndex >= allAssets.value.length) nextIndex = 0
  const nextServer = allAssets.value[nextIndex]
  if (nextServer) {
    selectHost(nextServer.id)
  }
}

function handleKeyDown(e) {
  if (!props.isOpen || props.isMinimized) return
  if (e.key === 'Escape') {
    if (showHostDropdown.value) {
      showHostDropdown.value = false
      return
    }
    if (showTerminalLockModal.value) { showTerminalLockModal.value = false; return }
    if (showTerminalCloseModal.value) { showTerminalCloseModal.value = false; return }
    if (showFileManagerUnlockModal.value) { showFileManagerUnlockModal.value = false; return }
    if (showTerminalUnlockModal.value) { showTerminalUnlockModal.value = false; return }
    if (showGuardrailModal.value) { showGuardrailModal.value = false; return }
    if (showMaintenanceModal.value) { showMaintenanceModal.value = false; return }
    if (showFileManagerModal.value) return
    handleClose()
    return
  }
  const tag = (e.target?.tagName || '').toUpperCase()
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag) || e.target?.isContentEditable || e.target?.closest?.('.xterm')) {
    return
  }
  if (e.key === '[') {
    navigateHost(-1)
  } else if (e.key === ']') {
    navigateHost(1)
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeyDown)
  if (props.serverId) {
    loadServerData()
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown)
  stopLeaseCountdown()
  stopAptBgPoll()
})

// Mode Pemeliharaan (Maintenance Mode)
const showMaintenanceModal = ref(false)

function openMaintenanceModal() {
  showMaintenanceModal.value = true
}

function onMaintenanceUpdated(data) {
  if (server.value) {
    server.value.is_maintenance = data.is_maintenance ? 1 : 0
    server.value.maintenance_until = data.maintenance_until
    server.value.maintenance_reason = data.maintenance_reason
    emit('server-updated', server.value)
  }
}

const aptRunnerOpen = ref(false)
const aptRunnerMinimized = ref(false)
const aptTaskRunning = ref(false)
const aptTaskId = ref(null)
const aptTaskUnit = ref('APT_UPDATE')
const aptTaskDetail = ref('')
const aptTaskStartedAt = ref(null)
const aptElapsedSec = ref(0)
let aptBgPollTimer = null
let aptElapsedTimer = null

const aptTaskLabel = computed(() => {
  if (aptTaskUnit.value === 'APT_UPDATE') return 'Update OS Package Index'
  if (aptTaskUnit.value === 'APT_UPGRADE' || aptTaskUnit.value === 'APT_UPGRADE_INTERACT') return 'Upgrade OS Packages'
  if (aptTaskUnit.value === 'APT_FIX') return 'Repair OS Packages'
  if (aptTaskUnit.value === 'PKG_UPGRADE') return `Upgrade Package: ${aptTaskDetail.value || ''}`
  if (aptTaskUnit.value === 'PKG_CLEAN') return 'Clean Package Cache'
  return 'OS Package Operation'
})

const aptElapsedFormatted = computed(() => {
  const m = Math.floor(aptElapsedSec.value / 60)
  const s = aptElapsedSec.value % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
})

function stopAptBgPoll() {
  if (aptBgPollTimer) { clearInterval(aptBgPollTimer); aptBgPollTimer = null }
  if (aptElapsedTimer) { clearInterval(aptElapsedTimer); aptElapsedTimer = null }
}

function startAptBgPoll() {
  stopAptBgPoll()
  const updateElapsed = () => {
    if (!aptTaskStartedAt.value) return
    const ms = typeof aptTaskStartedAt.value === 'number'
      ? aptTaskStartedAt.value
      : Date.parse(String(aptTaskStartedAt.value).endsWith('Z') ? aptTaskStartedAt.value : `${aptTaskStartedAt.value}Z`)
    if (ms && !Number.isNaN(ms)) aptElapsedSec.value = Math.max(0, Math.floor((Date.now() - ms) / 1000))
  }
  updateElapsed()
  aptElapsedTimer = setInterval(updateElapsed, 1000)
  aptBgPollTimer = setInterval(async () => {
    if (!aptTaskRunning.value || aptRunnerOpen.value || !aptTaskId.value) return
    const token = localStorage.getItem('pantau_token') || ''
    try {
      const res = await fetch(`/api/logs/request/${aptTaskId.value}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      const data = await res.json().catch(() => ({}))
      if (res.ok && (data.status === 'success' || data.status === 'failed')) {
        stopAptBgPoll()
        aptTaskRunning.value = false
        const ok = data.status === 'success'
        toast.notify({
          type: ok ? 'success' : 'error',
          title: ok ? `${aptTaskLabel.value} Completed` : `${aptTaskLabel.value} Failed`,
          message: ok ? 'OS package operation finished. Click to view output.' : 'OS package operation failed. Click to inspect output.',
          serverName: server.value?.hostname || 'Host',
          durationSecs: aptElapsedSec.value,
          desktop: true,
          onClick: () => { aptRunnerOpen.value = true },
        })
        await onAptTaskCompleted({ ok })
      }
    } catch (_) {}
  }, 2500)
}

async function checkActiveAptTask() {
  if (!currentServerId.value || !userPerms.value.can_apt) return
  const token = localStorage.getItem('pantau_token') || ''
  try {
    const res = await fetch(`/api/servers/${currentServerId.value}/apt/active`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    const data = await res.json().catch(() => ({}))
    if (res.ok && data?.active?.id) {
      aptTaskId.value = data.active.id
      aptTaskUnit.value = data.active.unit
      aptTaskDetail.value = data.active.detail || ''
      aptTaskStartedAt.value = data.active.created_at || Date.now()
      aptTaskRunning.value = true
      startAptBgPoll()
    } else {
      aptTaskRunning.value = false
      stopAptBgPoll()
    }
  } catch (_) {}
}

async function startAptTask(unit, detail = '') {
  if (!currentServerId.value || !isServerOnline(server.value)) return
  try {
    const token = localStorage.getItem('pantau_token') || ''
    const res = await fetch('/api/logs/request', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        server_id: currentServerId.value,
        unit,
        detail: detail || undefined,
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      if (res.status === 409) {
        const activeRes = await fetch(`/api/servers/${currentServerId.value}/apt/active`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        })
        const activeData = await activeRes.json().catch(() => ({}))
        if (activeData?.active?.id) {
          aptTaskId.value = activeData.active.id
          aptTaskUnit.value = activeData.active.unit
          aptTaskDetail.value = activeData.active.detail || ''
          aptTaskStartedAt.value = activeData.active.created_at || Date.now()
          aptTaskRunning.value = true
          aptRunnerMinimized.value = false
          aptRunnerOpen.value = true
          startAptBgPoll()
          return
        }
      }
      toast.error(data.detail || 'Failed to start OS package operation')
      return
    }
    aptTaskId.value = data.id
    aptTaskUnit.value = unit
    aptTaskDetail.value = detail || ''
    aptTaskStartedAt.value = Date.now()
    aptTaskRunning.value = true
    aptRunnerMinimized.value = false
    aptRunnerOpen.value = true
    startAptBgPoll()
  } catch (err) {
    toast.error('Failed to start OS package operation: ' + (err.message || 'Error'))
  }
}

async function triggerOSUpdate() {
  if (!isServerOnline(server.value) || aptTaskRunning.value) return
  await startAptTask('APT_UPDATE')
}

async function triggerOSUpgrade() {
  if (!isServerOnline(server.value) || aptTaskRunning.value || (server.value?.apt_upgradable || 0) <= 0) return
  const ok = await confirmAction({
    title: 'Upgrade OS Packages',
    message: `Upgrade ${server.value?.apt_upgradable || 0} operating system packages on ${server.value?.hostname}?`,
    confirmText: 'Upgrade Packages',
    variant: 'warning',
  })
  if (!ok) return
  await startAptTask('APT_UPGRADE')
}

const refreshingPackages = ref(false)
const pkgLogTarget = ref('')

function openPackageLogs(pkgName) {
  if (!pkgName) return
  pkgLogTarget.value = pkgName
}

async function refreshPackagesOnDemand() {
  if (!currentServerId.value || !isServerOnline(server.value) || refreshingPackages.value) return
  refreshingPackages.value = true
  try {
    const token = localStorage.getItem('pantau_token')
    const headers = { 'Content-Type': 'application/json' }
    if (token) headers.Authorization = `Bearer ${token}`
    const res = await fetch('/api/logs/request', {
      method: 'POST',
      headers,
      body: JSON.stringify({ server_id: currentServerId.value, unit: 'PKG_LIST' }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)

    for (let i = 0; i < 60; i++) {
      await new Promise(r => setTimeout(r, 600))
      const poll = await fetch(`/api/logs/request/${data.id}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      const pData = await poll.json().catch(() => ({}))
      if (pData.status === 'success') {
        const pkgRes = await fetch(`/api/servers/${currentServerId.value}/packages`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        })
        const pkgJson = await pkgRes.json().catch(() => ({}))
        if (pkgJson.packages) packagesList.value = pkgJson.packages
        toast.success(`Package inventory refreshed (${(packagesList.value || []).length} packages)`)
        return
      }
      if (pData.status === 'failed') {
        throw new Error(pData.result || 'Failed to scan packages on host')
      }
    }
    throw new Error('Timed out waiting for package inventory scan')
  } catch (err) {
    toast.error('Failed to refresh packages: ' + (err.message || 'Error'))
  } finally {
    refreshingPackages.value = false
  }
}

async function triggerClearPackageCache(pkgName) {
  if (!pkgName || !currentServerId.value || !isServerOnline(server.value)) return
  const ok = await confirmAction({
    title: 'Clear Package Cache',
    message: `Clear cached .deb archive files for '${pkgName}' on ${server.value?.hostname}?`,
    confirmText: 'Clear Cache',
    variant: 'warning',
  })
  if (!ok) return
  try {
    const token = localStorage.getItem('pantau_token')
    const headers = { 'Content-Type': 'application/json' }
    if (token) headers.Authorization = `Bearer ${token}`
    const res = await fetch('/api/logs/request', {
      method: 'POST',
      headers,
      body: JSON.stringify({ server_id: currentServerId.value, unit: 'PKG_CLEAR_CACHE', detail: pkgName }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)

    for (let i = 0; i < 20; i++) {
      await new Promise(r => setTimeout(r, 500))
      const poll = await fetch(`/api/logs/request/${data.id}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      const pData = await poll.json().catch(() => ({}))
      if (pData.status === 'success') {
        toast.success(pData.result || `Package cache cleared for ${pkgName}`)
        return
      }
      if (pData.status === 'failed') {
        throw new Error(pData.result || 'Failed to clear package cache')
      }
    }
    throw new Error('Timed out waiting for cache cleanup')
  } catch (err) {
    toast.error('Failed to clear package cache: ' + (err.message || 'Error'))
  }
}

async function triggerPackageUpgrade(pkgName) {
  if (!pkgName || !isServerOnline(server.value) || aptTaskRunning.value) return
  const ok = await confirmAction({
    title: 'Upgrade Package',
    message: `Upgrade package '${pkgName}' on ${server.value?.hostname}?`,
    confirmText: 'Upgrade Package',
    variant: 'warning',
  })
  if (!ok) return
  await startAptTask('PKG_UPGRADE', pkgName)
}

async function onAptTaskCompleted() {
  aptTaskRunning.value = false
  stopAptBgPoll()
  await loadServerData()
  emit('refresh-problems')
  if (server.value) emit('server-updated', server.value)
}

function openGuardrailConfirm(action) {
  if (!isServerOnline(server.value)) return
  guardrailAction.value = action
  showGuardrailModal.value = true
}

async function restartService(unitName) {
  const ok = await confirmAction({
    title: 'Restart Service',
    message: t('confirm_restart_service', { unit: unitName }),
    confirmText: 'Restart',
    variant: 'warning',
  })
  if (!ok) return
  await dispatchAction('restart_service', { name: unitName, unit: unitName })
}

async function handleServiceAction({ action, unit }) {
  if (action === 'restart_service') {
    return restartService(unit)
  }
  const verbMap = {
    start_service: 'Start',
    stop_service: 'Stop',
    reload_service: 'Reload',
    enable_service: 'Enable Autostart',
    disable_service: 'Disable Autostart',
  }
  const verb = verbMap[action] || 'Execute'
  const ok = await confirmAction({
    title: `${verb} Service`,
    message: `${verb} systemd service '${unit}' on target host?`,
    confirmText: verb,
    variant: action === 'stop_service' || action === 'disable_service' ? 'danger' : 'warning',
  })
  if (!ok) return
  await dispatchAction(action, { name: unit, unit })
}

function handleMonitoredUpdated({ ok, message }) {
  if (ok) {
    toast.success(message || 'Monitored services updated')
    loadServerData()
  } else {
    toast.error(message || 'Failed to update monitored services')
  }
}

async function handleMonitorPort({ service_name, port, process_name }) {
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${currentServerId.value}/services/add`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ service_name, port, process_name, is_core: true }),
    })
    const data = await res.json()
    if (res.ok && data.ok) {
      toast.success(data.message)
      loadServerData()
    } else {
      toast.error(data.detail || 'Failed to monitor port as service')
    }
  } catch (err) {
    toast.error(t('msg_conn_failed') + err.message)
  }
}

async function handleFirewallPort({ port, rule }) {
  const isDeny = rule === 'deny'
  const ok = await confirmAction({
    title: isDeny ? 'Block Port (Firewall)' : 'Allow Port (Firewall)',
    message: `${isDeny ? 'Block' : 'Allow'} traffic on port '${port}' via host firewall?`,
    confirmText: isDeny ? 'Block Port' : 'Allow Port',
    variant: isDeny ? 'danger' : 'warning',
  })
  if (!ok) return
  await dispatchAction('firewall_port_rule', { port, rule })
}

async function handleGenericAction({ action, params }) {
  await dispatchAction(action, params)
}

async function handleFimAck(eventId) {
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${currentServerId.value}/fim/${eventId}/ack`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    })
    const data = await res.json()
    if (res.ok && data.ok) { toast.success(data.message); loadServerData() }
    else { toast.error(data.detail || 'Failed to acknowledge FIM event') }
  } catch (err) { toast.error(t('msg_conn_failed') + err.message) }
}

async function handleFimUnack(eventId) {
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${currentServerId.value}/fim/${eventId}/unack`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    })
    const data = await res.json()
    if (res.ok && data.ok) { toast.success(data.message); loadServerData() }
    else { toast.error(data.detail || 'Failed to revert FIM acknowledgment') }
  } catch (err) { toast.error(t('msg_conn_failed') + err.message) }
}

async function handleFimAckAll() {
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${currentServerId.value}/fim/ack-all`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    })
    const data = await res.json()
    if (res.ok && data.ok) { toast.success(data.message); loadServerData() }
    else { toast.error(data.detail || 'Failed to acknowledge FIM events') }
  } catch (err) { toast.error(t('msg_conn_failed') + err.message) }
}

async function handleUserAction({ action, params }) {
  const uname = params?.username || ''
  if (action === 'user_create') {
    return dispatchAction('user_create', params)
  }
  const verbMap = { user_lock: 'Lock Account', user_unlock: 'Unlock Account', user_delete: 'Delete Account' }
  const ok = await confirmAction({
    title: verbMap[action] || 'User Action',
    message: action === 'user_delete'
      ? `Delete Linux user '${uname}' from target host?`
      : `${verbMap[action] || action} for '${uname}'?`,
    confirmText: verbMap[action] || 'Confirm',
    variant: action === 'user_delete' ? 'danger' : 'warning',
  })
  if (!ok) return
  await dispatchAction(action, params)
}

async function killProcess(payload) {
  const pid = typeof payload === 'object' ? payload.pid : payload
  const signal = typeof payload === 'object' && payload.signal ? payload.signal : 'SIGTERM'
  const pname = typeof payload === 'object' ? payload.pname : ''
  const isKill = signal === 'SIGKILL'
  const msg = isKill
    ? `Force terminate (SIGKILL) process PID ${pid} (${pname || 'process'})?`
    : `Send ${signal} to process PID ${pid} (${pname || 'process'})?`
  const ok = await confirmAction({
    title: 'Process Signal Confirmation',
    message: msg,
    confirmText: `Send ${signal}`,
    variant: isKill ? 'danger' : 'warning',
  })
  if (!ok) return
  await dispatchAction('kill_process', { pid, signal, pname })
}

async function terminateSSHSession(user, tty) {
  const ok = await confirmAction({
    title: 'Terminate SSH Session',
    message: t('confirm_sever_ssh', { user, tty }),
    confirmText: 'Terminate',
    variant: 'danger',
  })
  if (!ok) return
  await dispatchAction('terminate_session', { user, tty })
}

async function terminateSSHSessionFromProblem(problemId) {
  const ok = await confirmAction({
    title: 'Terminate SSH Session',
    message: t('confirm_sever_ssh_incident'),
    confirmText: 'Terminate',
    variant: 'danger',
  })
  if (!ok) return
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/problems/${problemId}/terminate-ssh`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` }
    })
    const data = await res.json()
    if (data.ok) {
      toast.success(t('msg_ssh_sever_sent'))
      loadServerData()
    } else {
      toast.error(t('msg_failed') + (data.detail || 'Error'))
    }
  } catch (err) {
    toast.error(t('msg_conn_failed') + err.message)
  }
}

async function handleWorkspaceProblemAck(problemId) {
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/problems/${problemId}/ack`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      }
    })
    const data = await res.json()
    if (data.ok) {
      loadServerData()
      emit('server-updated')
      emit('refresh-problems')
    } else {
      toast.error(data.detail || 'Failed to acknowledge incident')
    }
  } catch (err) {
    console.error('Failed to acknowledge problem in workspace:', err)
  }
}

async function dispatchAction(action, params) {
  const token = localStorage.getItem('pantau_token')
  actionBusy.value = true
  try {
    const res = await fetch(`/api/servers/${currentServerId.value}/actions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ action, params }),
    })
    const data = await res.json()
    if (data.ok) {
      toast.success(data.message)
      loadServerData()
      setTimeout(() => {
        if (props.isOpen) loadServerData()
        actionBusy.value = false
      }, 2200)
    } else {
      actionBusy.value = false
      toast.error(t('msg_failed') + (data.detail || 'Error'))
    }
  } catch (err) {
    actionBusy.value = false
    toast.error(t('msg_conn_failed') + err.message)
  }
}
</script>
