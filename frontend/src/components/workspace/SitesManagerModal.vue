<template>
  <div v-if="open" class="fixed inset-0 z-[10000] flex items-center justify-center bg-black/80 backdrop-blur-sm transition-all" :class="isFullWindow ? 'p-0' : 'p-4'">
    <div class="bg-noc-surface border border-cyan-500/50 shadow-2xl flex flex-col overflow-hidden font-mono transition-all" :class="isFullWindow ? 'w-full h-full rounded-none border-none' : 'w-[95vw] max-w-[1320px] h-[86vh] min-h-[580px] rounded-xl'">
      <!-- Titlebar -->
      <div class="bg-noc-void border-b border-cyan-500/20 px-4 py-2.5 flex items-center justify-between shrink-0 select-none">
        <div class="flex items-center gap-2.5">
          <span class="px-2 py-0.5 rounded bg-cyan-950/80 border border-cyan-500/40 text-cyan-300 font-bold text-xs">Sites & Database Manager</span>
          <span class="text-sm font-bold text-gray-100">{{ server?.hostname }}</span>
          <span class="text-xs text-cyan-400">({{ server?.ip_address }})</span>
        </div>
        <div class="flex items-center gap-1.5">
          <button type="button" @click="isFullWindow = !isFullWindow" class="px-2.5 py-1 rounded bg-gray-800/80 hover:bg-gray-700 text-gray-200 text-xs cursor-pointer" :title="isFullWindow ? 'Restore window' : 'Full window'">
            {{ isFullWindow ? 'Restore' : 'Full Window' }}
          </button>
          <button type="button" @click="popoutWindow" class="px-2.5 py-1 rounded bg-gray-800/80 hover:bg-gray-700 text-cyan-300 text-xs cursor-pointer inline-flex items-center gap-1" title="Open in new browser tab">
            <span>New Tab</span>
            <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
          </button>
          <button type="button" @click="$emit('close')" class="px-2.5 py-1 rounded bg-rose-950/70 hover:bg-rose-900 text-rose-200 text-xs cursor-pointer" title="Close (Esc)">
            Close
          </button>
        </div>
      </div>

      <!-- 3 Sub-tabs: List | Vhost | Database -->
      <div class="bg-noc-surface border-b border-cyan-500/20 px-4 py-1.5 flex items-center gap-2 shrink-0">
        <button v-for="t in subTabs" :key="t.id" type="button" @click="activeTab = t.id" class="px-3 py-1 rounded text-xs font-semibold cursor-pointer border transition" :class="activeTab === t.id ? 'bg-cyan-950/80 text-cyan-300 border-cyan-500/60 font-bold' : 'text-gray-400 hover:text-gray-100 border-transparent'">
          {{ t.label }}
        </button>
      </div>

      <!-- Body -->
      <div class="flex-1 overflow-auto p-4">
        <SitesListPane
          v-if="activeTab === 'list'"
          :server-id="server.id"
          :is-online="isOnline"
          :is-viewer="isViewer"
          :can-manage="canManageSites"
          @open-file-manager="p => $emit('open-file-manager', p)"
          @open-vhost="s => { selectedSiteForVhost = s; activeTab = 'vhost' }"
        />
        <WebServerConfigPane
          v-else-if="activeTab === 'vhost'"
          :server-id="server.id"
          :is-online="isOnline"
          :can-manage="canManageSites"
          :initial-site="selectedSiteForVhost"
        />
        <DbHeidiPane
          v-else-if="activeTab === 'database'"
          :server-id="server.id"
          :can-manage="canManageDb"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useModalEsc } from '../../utils/useModalEsc'
import SitesListPane from './tabs/SitesListPane.vue'
import WebServerConfigPane from './tabs/WebServerConfigPane.vue'
import DbHeidiPane from './tabs/DbHeidiPane.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  server: { type: Object, default: () => ({}) },
  initialTab: { type: String, default: 'list' },
  isOnline: { type: Boolean, default: true },
  isViewer: { type: Boolean, default: false },
  canManageSites: { type: Boolean, default: false },
  canManageDb: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'open-file-manager'])

const subTabs = [
  { id: 'list', label: 'List' },
  { id: 'vhost', label: 'Vhost' },
  { id: 'database', label: 'Database' },
]
const activeTab = ref(props.initialTab || 'list')
const isFullWindow = ref(false)
const selectedSiteForVhost = ref(null)

watch(() => props.initialTab, (val) => { if (val) activeTab.value = val })
function popoutWindow() {
  window.open(`/?standalone=sites&sid=${props.server.id}&sub=${activeTab.value}`, `pantau_sites_${props.server.id}`, 'noopener')
}

useModalEsc(() => props.open, () => emit('close'))
</script>
