<template>
  <div class="space-y-4 font-mono text-xs">
    <template v-if="!isStandalone">
      <div class="flex flex-wrap items-center justify-between gap-2 bg-noc-void/70 border border-cyan-500/20 rounded-xl px-4 py-3">
      <div>
        <h3 class="text-sm font-bold text-cyan-300">Deployed Sites & Database Workspace</h3>
        <p class="text-[11px] text-gray-400">Auto-detected web apps, vhost configs (Nginx / Apache2 / HTTPD / Caddy / OpenLiteSpeed), and local MySQL database manager.</p>
      </div>
      <div class="flex items-center gap-2">
        <button v-if="isViewer || canManageSites" type="button" @click="openModal('list')" class="px-3 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer">Open Sites Manager</button>
        <button v-if="isViewer || canManageSites" type="button" @click="openModal('vhost')" class="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-sky-300 border border-sky-700/50 font-semibold cursor-pointer">Vhost Editor</button>
        <button v-if="isViewer || canManageDb" type="button" @click="openModal('database')" class="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-emerald-300 border border-emerald-700/50 font-semibold cursor-pointer">Database (HeidiSQL)</button>
      </div>
    </div>

      <SitesListPane
        v-if="isViewer || canManageSites"
        :server-id="serverId"
        :is-online="isOnline"
        :is-viewer="isViewer"
        :can-manage="canManageSites"
        :refresh-key="sitesRefreshKey"
        @open-file-manager="p => $emit('open-file-manager', p)"
        @open-vhost="openVhostFromRow"
      />
    </template>

    <SitesManagerModal
      :open="showModal"
      :server="server"
      :initial-tab="modalTab"
      :initial-site="modalSite"
      :start-full-window="isStandalone"
      :is-online="isOnline"
      :is-viewer="isViewer"
      :can-manage-sites="canManageSites"
      :can-manage-db="canManageDb"
      @close="closeModal"
      @sites-changed="sitesRefreshKey++"
      @open-file-manager="p => { showModal = false; $emit('open-file-manager', p) }"
    />
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import SitesListPane from './SitesListPane.vue'
import SitesManagerModal from '../SitesManagerModal.vue'

defineProps({
  serverId: { type: [Number, String], required: true },
  server: { type: Object, required: true },
  isOnline: { type: Boolean, default: true },
  isViewer: { type: Boolean, default: false },
  canManageSites: { type: Boolean, default: false },
  canManageDb: { type: Boolean, default: false },
})
defineEmits(['open-file-manager'])

const showModal = ref(false)
const modalTab = ref('list')
const modalSite = ref(null)
const sitesRefreshKey = ref(0)
const isStandalone = ref(false)

const openModal = (tab) => {
  modalSite.value = null
  modalTab.value = tab
  showModal.value = true
}
const openVhostFromRow = (site) => {
  modalSite.value = site || null
  modalTab.value = 'vhost'
  showModal.value = true
}
const closeModal = () => {
  showModal.value = false
  sitesRefreshKey.value++
}

onMounted(() => {
  const params = new URLSearchParams(window.location.search)
  if (params.get('standalone') === 'sites') {
    const sub = params.get('sub')
    isStandalone.value = true
    modalTab.value = ['list', 'vhost', 'database'].includes(sub) ? sub : 'list'
    showModal.value = true
  }
})
</script>
