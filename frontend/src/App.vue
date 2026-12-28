<template>
  <!-- AUTH LOADING SPLASH -->
  <div v-if="store.authChecking" class="min-h-screen bg-noc-void text-noc-text flex flex-col items-center justify-center select-none">
    <div class="flex flex-col items-center gap-3.5">
      <div class="w-11 h-11 rounded-lg bg-noc-surface border border-noc-border flex items-center justify-center text-noc-accent">
        <svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/><rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
          <line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>
        </svg>
      </div>
      <div class="text-xs text-noc-muted tracking-wide flex items-center gap-2">
        <span>Loading Pantau Server...</span>
      </div>
    </div>
  </div>

  <!-- LOGIN GATE -->
  <LoginModal v-else-if="!store.currentUser" @logged-in="onLoggedIn" />

  <!-- AUTHENTICATED: NOC CONTROL PLANE -->
  <div v-else class="min-h-screen bg-noc-void text-noc-text flex flex-col font-sans select-text">
    <Navbar
      :active-tab="activeTab"
      :server-count="store.servers.length"
      :problem-count="store.activeProblemsCount"
      :ssh-alert-count="store.activeSSHCount"
      :unread-message-count="store.unreadMessagesCount"
      :user="store.currentUser"
      @nav="handleNav"
      @logout="handleLogout"
      @open-theme="store.themeModalOpen = true"
      @open-messages="toggleNotificationPopover"
    />

    <!-- GLOBAL DANGER ALERT BANNER -->
    <div
      v-if="store.activeDangerIncidents.length > 0"
      @click="handleNav('incidents')"
      class="border-b px-4 py-2 cursor-pointer transition select-none"
      style="background-color: var(--status-danger-bg); border-color: var(--status-danger-border); color: var(--status-danger-text);"
      role="alert"
    >
      <div class="max-w-[1650px] mx-auto flex items-center justify-between gap-3 text-xs">
        <div class="flex items-center gap-2.5 min-w-0">
          <span class="w-2 h-2 rounded-full bg-rose-500 shrink-0"></span>
          <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
            <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
          </svg>
          <span class="font-bold uppercase tracking-wider shrink-0">DANGER ({{ store.activeDangerIncidents.length }})</span>
          <span class="truncate opacity-95">{{ store.dangerBannerSummary }}</span>
        </div>
        <span class="px-2 py-0.5 rounded font-bold text-[11px] shrink-0 border" style="border-color: var(--status-danger-border);">View Incidents</span>
      </div>
    </div>

    <!-- MAIN CONTENT VIEWPORT (VUE ROUTER OR FULL-PAGE WORKSPACE) -->
    <main class="flex-1 max-w-[1650px] w-full mx-auto px-3 sm:px-5 pt-3 sm:pt-5 pb-28 sm:pb-32">
      <ServerWorkspaceModal
        v-if="store.isWorkspaceOpen && !store.isWorkspaceMinimized"
        :server-id="store.workspaceServerId ?? undefined"
        :is-open="store.isWorkspaceOpen"
        :is-minimized="store.isWorkspaceMinimized"
        :initial-floating-tool="store.initialFloatingTool ?? undefined"
        :assets-list="store.servers"
        :current-user="store.currentUser"
        @close="store.closeWorkspace"
        @minimize="store.minimizeWorkspace"
        @switch-server="store.onWorkspaceSwitchServer"
        @server-updated="store.onServerUpdated"
        @refresh-problems="store.fetchProblems"
      />
      <router-view v-else v-slot="{ Component }">
        <component
          :is="Component"
          :servers="store.servers"
          :problems="store.problems"
          :probing-server-id="store.probingNodeId"
          :current-user="store.currentUser"
          @inspect-node="store.openWorkspace"
          @open-workspace="store.openWorkspace"
          @nav="handleNav"
          @refresh-problems="store.fetchProblems"
          @probe-node="store.handleProbeNode"
          @server-updated="store.fetchServers"
        />
      </router-view>
    </main>

    <!-- FOOTER STATUS BAR -->
    <footer class="border-t border-noc-border bg-noc-surface py-2 px-6 flex items-center justify-between text-xs text-noc-muted fixed bottom-0 left-0 right-0 z-30">
      <div class="flex items-center gap-2.5">
        <span class="text-noc-sub font-semibold">Pantau Server</span>
        <span>·</span>
        <span class="font-mono text-[11px]">{{ t('footer_hotkeys') }}</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="w-2 h-2 rounded-full bg-emerald-400"></span>
        <span class="text-emerald-400 font-medium">{{ t('footer_live_synced') }}</span>
      </div>
    </footer>

    <div class="fixed bottom-10 right-6 z-[100040] flex flex-wrap-reverse items-end justify-end gap-2 max-w-[calc(100vw-3rem)] pointer-events-none">
      <MinimizedModalsTray />
      <WorkspaceShelfTray
        v-if="store.isWorkspaceOpen && store.isWorkspaceMinimized"
        :workspace-host="store.workspaceHost ?? undefined"
        @restore="store.restoreWorkspace"
        @close="store.closeWorkspace"
      />
    </div>

    <ThemeCustomizerModal :is-open="store.themeModalOpen" @close="store.themeModalOpen = false" />
    <ProblemDetailModal
      :is-open="Boolean(store.incidentDetailProblem)"
      :problem="store.incidentDetailProblem ?? undefined"
      :current-user="store.currentUser"
      :inside-workspace="store.incidentDetailInsideWorkspace"
      @close="store.closeIncidentDetail"
      @open-server="handleIncidentOpenServer"
      @open-endpoint-history="handleIncidentOpenEndpointHistory"
      @ack-problem="handleIncidentAck"
      @ignore-problem="handleIncidentOpenIgnore"
      @approve-ssh="handleIncidentOpenApproveSsh"
      @terminate-ssh="handleIncidentTerminateSsh"
    />
    <IgnoreProblemModal
      :is-open="Boolean(incidentToIgnore)"
      :problem="incidentToIgnore ?? undefined"
      :current-user="store.currentUser"
      @close="incidentToIgnore = null"
      @ignored="handleIncidentIgnored"
    />
    <ApproveSshModal
      :is-open="Boolean(incidentToApproveSsh)"
      :problem="incidentToApproveSsh ?? undefined"
      :current-user="store.currentUser"
      @close="incidentToApproveSsh = null"
      @approved="store.fetchServers(); store.fetchProblems()"
    />
    <EndpointHistoryModal :probe="incidentHistoryProbe ?? undefined" @close="incidentHistoryProbe = null" />
    <NotificationPopover
      :is-open="notifPopoverOpen"
      :anchor-rect="notifBellRect"
      @close="notifPopoverOpen = false"
      @open-history="notifPopoverOpen = false; store.messageBoxOpen = true"
      @open-asset="handleOpenMessageAsset"
    />
    <NotificationHistoryModal
      :is-open="store.messageBoxOpen"
      @close="store.messageBoxOpen = false"
      @open-asset="handleOpenMessageAsset"
    />
    <MessageNotificationPopup />
    <NocToastContainer />
    <NocConfirmModal />
  </div>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from './i18n'
import { useControlPlaneStore } from './stores/controlPlane'
import { NAV_HOTKEY_MAP } from './config/navigation'
import { applyStoredPreferences } from './config/preferences'
import { apiFetch } from './utils/api'
import { confirmAction, useToast } from './utils/useToast'
import type { OperatorMessageItem, ProblemItem, TabName, User } from './types/api'
import Navbar from './components/Navbar.vue'
import ThemeCustomizerModal from './components/common/ThemeCustomizerModal.vue'
import MinimizedModalsTray from './components/common/MinimizedModalsTray.vue'
import NotificationPopover from './components/common/NotificationPopover.vue'
import NotificationHistoryModal from './components/common/NotificationHistoryModal.vue'
import MessageNotificationPopup from './components/common/MessageNotificationPopup.vue'
import NocToastContainer from './components/common/NocToastContainer.vue'
import NocConfirmModal from './components/common/NocConfirmModal.vue'
import WorkspaceShelfTray from './components/common/WorkspaceShelfTray.vue'
import LoginModal from './components/LoginModal.vue'

const ServerWorkspaceModal = defineAsyncComponent(() => import('./components/ServerWorkspaceModal.vue'))
const ProblemDetailModal = defineAsyncComponent(() => import('./components/dashboard/ProblemDetailModal.vue'))
const IgnoreProblemModal = defineAsyncComponent(() => import('./components/dashboard/IgnoreProblemModal.vue'))
const ApproveSshModal = defineAsyncComponent(() => import('./components/incidents/modals/ApproveSshModal.vue'))
const EndpointHistoryModal = defineAsyncComponent(() => import('./components/assets/modals/EndpointHistoryModal.vue'))

const { t } = useI18n()
const store = useControlPlaneStore()
const toast = useToast()
const router = useRouter()
const route = useRoute()

const incidentToIgnore = ref<ProblemItem | null>(null)
const notifPopoverOpen = ref(false)
const notifBellRect = ref<DOMRect | null>(null)

function toggleNotificationPopover(event?: MouseEvent) {
  const el = event?.currentTarget as HTMLElement | null
  if (el) notifBellRect.value = el.getBoundingClientRect()
  notifPopoverOpen.value = !notifPopoverOpen.value
}
const incidentToApproveSsh = ref<ProblemItem | null>(null)
const incidentHistoryProbe = ref<{ id: number; name: string } | null>(null)

const activeTab = computed<string>(() => String(route.name || 'dashboard'))

function handleNav(tab: string) {
  if (store.isWorkspaceOpen && !store.isWorkspaceMinimized) {
    store.minimizeWorkspace()
  }
  const target: TabName = store.canAccessTab(tab) ? (tab as TabName) : 'dashboard'
  if (route.name !== target) router.push({ name: target })
}

function handleLogout() {
  store.handleLogout((tab) => router.push({ name: tab }))
}

function onLoggedIn(user: User) {
  store.onLoggedIn(user)
  if (!store.canAccessTab(activeTab.value)) handleNav('dashboard')
}

function handleIncidentOpenApproveSsh(prob: ProblemItem) {
  store.closeIncidentDetail()
  incidentToApproveSsh.value = prob
}

function handleIncidentOpenServer(sid: number) {
  store.closeIncidentDetail()
  if (store.servers.length > 0 && !store.servers.some(s => s.id === sid)) {
    toast.error(t('access_denied_node') || 'Access denied: You do not have permission for this asset.')
    return
  }
  store.openWorkspace(sid)
}

function handleOpenMessageAsset(msg: OperatorMessageItem) {
  if (msg.asset_type === 'endpoint') {
    store.requestedAssetCategory = 'endpoints'
    handleNav('assets')
    return
  }
  if (msg.asset_type === 'network_device') {
    store.requestedAssetCategory = 'network'
    handleNav('assets')
    return
  }
  if (msg.asset_id) {
    if (store.servers.length > 0 && !store.servers.some(s => s.id === msg.asset_id)) {
      toast.error(t('access_denied_node') || 'Access denied: You do not have permission for this asset.')
      return
    }
    store.openWorkspace(msg.asset_id, msg.workspace_tab || 'overview')
  } else {
    handleNav('incidents')
  }
}

function handleIncidentOpenEndpointHistory(p: ProblemItem) {
  store.closeIncidentDetail()
  if (p?.probe_id) {
    incidentHistoryProbe.value = { id: Number(p.probe_id), name: String(p.probe_name || p.hostname || 'Endpoint') }
  }
}

async function handleIncidentAck(pid: number) {
  try {
    const res = await apiFetch(`/api/problems/${pid}/ack`, { method: 'POST' })
    const data = await res.json()
    if (data.ok) {
      if (store.incidentDetailProblem?.id === pid) {
        store.incidentDetailProblem = {
          ...store.incidentDetailProblem,
          acknowledged_by: data.acknowledged_by,
          acknowledged_at: data.acknowledged_at,
        }
      }
      store.fetchProblems()
      store.incidentDetailOnRefresh?.()
    } else {
      toast.error(data.detail || 'Failed to acknowledge incident')
    }
  } catch (err) {
    console.error('Failed to acknowledge problem:', err)
    toast.error('Failed to acknowledge incident: network error')
  }
}

function handleIncidentOpenIgnore(p: ProblemItem) {
  incidentToIgnore.value = p
}

function handleIncidentIgnored(payload: any) {
  if (store.incidentDetailProblem && payload && store.incidentDetailProblem.id === payload.id) {
    store.incidentDetailProblem = {
      ...store.incidentDetailProblem,
      is_ignored: true,
      ignored_until: payload.ignored_until || null,
      ignored_reason: payload.ignored_reason ?? payload.reason ?? null,
    }
  }
  store.fetchProblems()
  store.incidentDetailOnRefresh?.()
}

async function handleIncidentTerminateSsh(prob: ProblemItem) {
  const ok = await confirmAction({
    title: 'Terminate SSH Session',
    message: 'Force-terminate this active SSH session now?',
    confirmText: 'Terminate',
    variant: 'danger',
  })
  if (!ok) return
  try {
    const res = await apiFetch(`/api/problems/${prob.id}/terminate-ssh`, { method: 'POST' })
    const data = await res.json()
    if (data.ok) {
      toast.success(data.message || 'SSH session termination signal sent.')
      store.closeIncidentDetail()
      store.fetchProblems()
      store.incidentDetailOnRefresh?.()
    } else {
      toast.error(data.detail || 'Failed to terminate SSH session.')
    }
  } catch (err) {
    console.error('Failed to terminate SSH session:', err)
    toast.error('Failed to terminate SSH session: network error')
  }
}

function handleGlobalKeydown(e: KeyboardEvent) {
  if (!store.currentUser || (store.isWorkspaceOpen && !store.isWorkspaceMinimized)) return
  const tag = (document.activeElement as HTMLElement | null)?.tagName || ''
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag)) return
  const target = NAV_HOTKEY_MAP[e.key]
  if (target) handleNav(target)
}

onMounted(async () => {
  applyStoredPreferences()
  await store.checkAuth()
  if (store.currentUser && !store.canAccessTab(activeTab.value)) handleNav('dashboard')
  window.addEventListener('keydown', handleGlobalKeydown)
  store.startPolling()
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleGlobalKeydown)
  store.stopPolling()
})
</script>
