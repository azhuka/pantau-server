<template>
  <!-- AUTH LOADING SPLASH -->
  <div v-if="authChecking" class="min-h-screen bg-[#06090f] text-gray-100 flex flex-col items-center justify-center font-mono select-none">
    <div class="flex flex-col items-center gap-4">
      <div class="w-12 h-12 rounded-xl bg-cyan-950/80 border border-cyan-500/50 flex items-center justify-center text-cyan-300 shadow-[0_0_20px_rgba(56,189,248,0.3)] animate-pulse">
        <svg class="w-6 h-6 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/><rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
          <line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>
        </svg>
      </div>
      <div class="text-xs text-cyan-400 tracking-widest uppercase flex items-center gap-2">
        <span class="w-2 h-2 rounded-full bg-cyan-400 animate-ping"></span>
        <span>INITIALIZING NOC CONTROL PLANE...</span>
      </div>
    </div>
  </div>

  <!-- LOGIN GATE -->
  <LoginModal v-else-if="!currentUser" @logged-in="onLoggedIn" />

  <!-- AUTHENTICATED: NOC CONTROL PLANE -->
  <div v-else class="min-h-screen bg-[#06090f] text-gray-100 flex flex-col font-sans select-text">
    <Navbar
      :active-tab="activeTab"
      :server-count="servers.length"
      :problem-count="activeProblemsCount"
      :ssh-alert-count="activeSSHCount"
      :user="currentUser"
      @nav="handleNav"
      @logout="handleLogout"
      @open-theme="themeModalOpen = true"
    />

    <!-- GLOBAL DANGER ALERT BANNER -->
    <div
      v-if="activeDangerIncidents.length > 0"
      @click="handleNav('incidents')"
      class="bg-gradient-to-r from-rose-950 via-red-900 to-rose-950 border-b border-rose-500/40 text-white px-4 py-2 cursor-pointer hover:brightness-110 transition select-none"
      role="alert"
    >
      <div class="max-w-[1650px] mx-auto flex items-center justify-between gap-3 text-xs font-mono">
        <div class="flex items-center gap-2.5 min-w-0">
          <span class="w-2.5 h-2.5 rounded-full bg-rose-400 animate-ping shrink-0"></span>
          <svg class="w-4 h-4 text-rose-200 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
            <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
          </svg>
          <span class="font-bold uppercase tracking-wider text-rose-100 shrink-0">DANGER ({{ activeDangerIncidents.length }})</span>
          <span class="text-rose-100/90 truncate">{{ dangerBannerSummary }}</span>
        </div>
        <span class="px-2 py-0.5 rounded bg-white/15 text-white font-bold text-[11px] shrink-0 border border-white/20">View Incidents</span>
      </div>
    </div>

    <!-- MAIN CONTENT VIEWPORT -->
    <main class="flex-1 max-w-[1650px] w-full mx-auto px-3 sm:px-5 pt-3 sm:pt-5 pb-28 sm:pb-32">
      <DashboardView
        v-if="activeTab === 'dashboard'"
        :servers="servers"
        :problems="problems"
        :current-user="currentUser"
        @inspect-node="openWorkspace"
        @nav="handleNav"
        @refresh-problems="fetchProblems"
      />
      <IncidentView v-else-if="activeTab === 'incidents'" :servers="servers" :current-user="currentUser" @open-workspace="openWorkspace" />
      <AssetTableView
        v-else-if="activeTab === 'assets'"
        :servers="servers"
        :probing-server-id="probingNodeId"
        :current-user="currentUser"
        @open-workspace="openWorkspace"
        @probe-node="handleProbeNode"
        @server-updated="fetchServers"
      />
      <AuditView v-else-if="activeTab === 'audit' && canAccessTab('audit')" />
      <SettingsView v-else-if="activeTab === 'settings' && canAccessTab('settings')" />
      <DashboardView v-else :servers="servers" :problems="problems" :current-user="currentUser" @inspect-node="openWorkspace" @nav="handleNav" @refresh-problems="fetchProblems" />
    </main>

    <!-- FOOTER STATUS BAR -->
    <footer class="border-t border-gray-800/80 bg-[#090d16]/95 backdrop-blur-md py-2.5 px-6 flex items-center justify-between text-xs text-gray-400 font-mono fixed bottom-0 left-0 right-0 z-30 shadow-2xl">
      <div class="flex items-center gap-3">
        <span class="text-gray-300 font-bold">PANTAU NOC CONTROL</span>
        <span>·</span>
        <span>{{ t('footer_hotkeys') }}</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="w-2 h-2 rounded-full bg-emerald-400 beacon-live"></span>
        <span class="text-emerald-400 font-semibold">{{ t('footer_live_synced') }}</span>
      </div>
    </footer>

    <ServerWorkspaceModal
      v-if="isWorkspaceOpen"
      :server-id="workspaceServerId"
      :is-open="isWorkspaceOpen"
      :is-minimized="isWorkspaceMinimized"
      :initial-floating-tool="initialFloatingTool"
      :assets-list="servers"
      :current-user="currentUser"
      @close="closeWorkspace"
      @minimize="minimizeWorkspace"
      @switch-server="onWorkspaceSwitchServer"
      @server-updated="onServerUpdated"
      @refresh-problems="fetchProblems"
    />

    <WorkspaceShelfTray
      v-if="isWorkspaceOpen && isWorkspaceMinimized"
      :workspace-host="workspaceHost"
      @restore="restoreWorkspace"
      @close="closeWorkspace"
    />

    <ThemeCustomizerModal :is-open="themeModalOpen" @close="themeModalOpen = false" />
    <NocToastContainer />
    <NocConfirmModal />
  </div>
</template>

<script setup>
import { useI18n } from './i18n'
import { useAppControlPlane } from './utils/useAppControlPlane'
import Navbar from './components/Navbar.vue'
import ThemeCustomizerModal from './components/common/ThemeCustomizerModal.vue'
import NocToastContainer from './components/common/NocToastContainer.vue'
import NocConfirmModal from './components/common/NocConfirmModal.vue'
import WorkspaceShelfTray from './components/common/WorkspaceShelfTray.vue'
import DashboardView from './components/dashboard/DashboardView.vue'
import AssetTableView from './components/assets/AssetTableView.vue'
import AuditView from './components/audit/AuditView.vue'
import SettingsView from './components/settings/SettingsView.vue'
import IncidentView from './components/incidents/IncidentView.vue'
import ServerWorkspaceModal from './components/ServerWorkspaceModal.vue'
import LoginModal from './components/LoginModal.vue'

const { t } = useI18n()

const {
  activeTab, workspaceServerId, isWorkspaceOpen, isWorkspaceMinimized, themeModalOpen,
  initialFloatingTool, probingNodeId, authChecking, currentUser, servers, problems,
  activeProblemsCount, activeSSHCount, activeDangerIncidents, dangerBannerSummary, workspaceHost,
  canAccessTab, handleNav, openWorkspace, minimizeWorkspace, restoreWorkspace, closeWorkspace,
  onWorkspaceSwitchServer, onServerUpdated, handleProbeNode, handleLogout, onLoggedIn,
  fetchServers, fetchProblems,
} = useAppControlPlane()
</script>
