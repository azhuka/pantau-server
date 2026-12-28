import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useControlPlaneStore } from '../stores/controlPlane'
import { LEGACY_HASH_TABS } from '../config/navigation'

const routes: RouteRecordRaw[] = [
  { path: '/', name: 'dashboard', component: () => import('../components/dashboard/DashboardView.vue') },
  { path: '/incidents', name: 'incidents', component: () => import('../components/incidents/IncidentView.vue') },
  { path: '/assets', name: 'assets', component: () => import('../components/assets/AssetTableView.vue') },
  { path: '/audit', name: 'audit', component: () => import('../components/audit/AuditView.vue'), meta: { tab: 'audit' } },
  { path: '/settings', name: 'settings', component: () => import('../components/settings/SettingsView.vue'), meta: { tab: 'settings' } },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  if (to.hash) {
    const legacyTab = to.hash.replace(/^#/, '')
    if (LEGACY_HASH_TABS.includes(legacyTab as (typeof LEGACY_HASH_TABS)[number])) {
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
