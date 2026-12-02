import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useControlPlaneStore } from '../stores/controlPlane'
import DashboardView from '../components/dashboard/DashboardView.vue'
import IncidentView from '../components/incidents/IncidentView.vue'
import AssetTableView from '../components/assets/AssetTableView.vue'
import AuditView from '../components/audit/AuditView.vue'
import SettingsView from '../components/settings/SettingsView.vue'

const routes: RouteRecordRaw[] = [
  { path: '/', name: 'dashboard', component: DashboardView },
  { path: '/incidents', name: 'incidents', component: IncidentView },
  { path: '/assets', name: 'assets', component: AssetTableView },
  { path: '/audit', name: 'audit', component: AuditView, meta: { tab: 'audit' } },
  { path: '/settings', name: 'settings', component: SettingsView, meta: { tab: 'settings' } },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  if (to.hash) {
    const legacyTab = to.hash.replace(/^#/, '')
    if (['incidents', 'assets', 'audit', 'settings'].includes(legacyTab)) {
      return { name: legacyTab }
    }
  }
  const store = useControlPlaneStore()
  const tabName = String(to.name || 'dashboard')
  if (store.currentUser && !store.canAccessTab(tabName)) {
    return { name: 'dashboard' }
  }
  return true
})

export default router
