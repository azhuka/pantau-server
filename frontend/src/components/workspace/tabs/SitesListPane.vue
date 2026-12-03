<template>
  <div class="space-y-3 font-mono text-xs">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <input v-model="search" type="text" placeholder="Filter by app, URL, web server, or path..." class="bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-xs text-gray-200 placeholder-gray-500 focus:outline-none focus:border-cyan-400 w-64" />
        <span class="text-[11px] text-gray-400">{{ filteredSites.length }} sites</span>
      </div>
      <div class="flex items-center gap-2">
        <button type="button" :disabled="!isOnline || syncing" @click="loadSites(true)" class="px-2.5 py-1.5 rounded bg-gray-800/80 hover:bg-gray-700 text-cyan-300 border border-cyan-700/50 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed transition" :title="isOnline ? 'Re-scan Nginx, Apache2, HTTPD, Caddy, and OpenLiteSpeed configs' : 'Server offline'">
          {{ syncing ? 'Scanning...' : 'Detect Sites' }}
        </button>
        <button type="button" :disabled="!canManage" @click="openAddModal" class="px-2.5 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed transition" :title="canManage ? 'Add site manually' : 'Requires Sites management permission'">
          + Add Site
        </button>
      </div>
    </div>

    <div v-if="feedback" class="px-3 py-2 rounded border text-xs flex items-center justify-between" :class="feedback.ok ? 'bg-emerald-950/40 border-emerald-700/60 text-emerald-200' : 'bg-rose-950/40 border-rose-700/60 text-rose-200'">
      <span>{{ feedback.msg }}</span>
      <button type="button" @click="feedback = null" class="text-gray-400 hover:text-white cursor-pointer" title="Dismiss">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      </button>
    </div>

    <div class="overflow-x-auto border border-gray-800 rounded-lg bg-noc-void/50">
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b border-gray-800 text-[11px] text-gray-400 uppercase bg-noc-surface/60">
            <th class="px-3 py-2">App Name</th>
            <th class="px-3 py-2">Site URL</th>
            <th class="px-3 py-2">Web Server</th>
            <th class="px-3 py-2">Directory / Upstream</th>
            <th class="px-3 py-2 text-right">Actions</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/60">
          <tr v-if="loading && !sites.length"><td colspan="5" class="px-3 py-8 text-center text-gray-500">Scanning deployed sites...</td></tr>
          <tr v-else-if="!paginatedSites.length"><td colspan="5" class="px-3 py-8 text-center text-gray-500">No sites found. Click "Detect Sites" or "+ Add Site".</td></tr>
          <tr v-for="site in paginatedSites" :key="site.id" class="hover:bg-cyan-950/20 transition">
            <td class="px-3 py-2 font-semibold text-gray-100">
              <span>{{ site.app_name }}</span>
              <span v-if="site.source === 'manual'" class="ml-1.5 text-[10px] px-1 py-0.5 rounded bg-amber-950/70 text-amber-300 border border-amber-700/50">manual</span>
              <div v-if="site.notes" class="text-[10px] text-gray-400 font-normal truncate max-w-[240px]">{{ site.notes }}</div>
            </td>
            <td class="px-3 py-2 text-cyan-300">
              <a :href="safeHref(site.site_url)" target="_blank" rel="noopener noreferrer" class="hover:underline">{{ site.site_url }}</a>
            </td>
            <td class="px-3 py-2">
              <span class="px-1.5 py-0.5 rounded text-[11px] bg-gray-800 text-gray-200 border border-gray-700">{{ site.web_server }}</span>
            </td>
            <td class="px-3 py-2 space-y-0.5">
              <button type="button" @click="$emit('open-file-manager', site.root_path)" class="text-emerald-300 hover:text-emerald-200 hover:underline cursor-pointer text-left block" title="Open in File Manager">
                {{ site.root_path }}
              </button>
              <div v-if="site.upstream_target" class="text-[10px] text-sky-300 truncate max-w-[260px]" :title="site.upstream_target">Upstream: {{ site.upstream_target }}</div>
            </td>
            <td class="px-3 py-2 text-right">
              <button v-if="isViewer || !canManage" type="button" @click="openExternalUrl(site.site_url)" class="inline-flex items-center justify-center w-[26px] h-[26px] rounded bg-gray-800 hover:bg-gray-700 text-cyan-300 border border-gray-700 cursor-pointer" title="Open Site in new tab">
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
              </button>
              <button v-else type="button" @click.stop="toggleMenu(site, $event)" class="px-2 h-[24px] min-w-[58px] rounded bg-gray-800/90 hover:bg-cyan-950 text-cyan-300 border border-cyan-700/50 text-[11px] font-semibold cursor-pointer inline-flex items-center justify-center gap-1">
                <span>Actions</span>
                <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <NocTablePagination v-model:page="page" v-model:pageSize="pageSize" :total="filteredSites.length" unitLabel="sites" :pageSizeOptions="[10, 25, 50]" />

    <Teleport to="body">
      <div v-if="menuSite" @click.stop :style="menuStyle" class="rounded-lg bg-noc-card border border-cyan-800/80 shadow-2xl z-[100020] py-1 font-mono text-xs divide-y divide-gray-800 select-none w-44">
        <div class="py-0.5">
          <button type="button" @click="openExternalUrl(menuSite.site_url); menuSite = null" class="w-full px-3 py-1.5 text-left text-cyan-300 hover:bg-cyan-950/80 cursor-pointer">Open Site</button>
          <button type="button" @click="$emit('open-file-manager', menuSite.root_path); menuSite = null" class="w-full px-3 py-1.5 text-left text-emerald-300 hover:bg-emerald-950/80 cursor-pointer">File Manager</button>
          <button v-if="menuSite.config_path" type="button" @click="$emit('open-vhost', menuSite); menuSite = null" class="w-full px-3 py-1.5 text-left text-sky-300 hover:bg-sky-950/80 cursor-pointer">Edit Vhost Config</button>
        </div>
        <div class="py-0.5">
          <button type="button" @click="openEditModal(menuSite); menuSite = null" class="w-full px-3 py-1.5 text-left text-gray-200 hover:bg-gray-800/80 cursor-pointer">Edit</button>
          <button type="button" @click="confirmDeleteTarget = menuSite; menuSite = null" class="w-full px-3 py-1.5 text-left text-rose-400 hover:bg-rose-950/60 cursor-pointer">Delete</button>
        </div>
      </div>

      <div v-if="showFormModal" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
        <div class="bg-noc-surface border border-cyan-500/50 rounded-xl w-full max-w-md p-4 space-y-3 font-mono text-xs shadow-2xl">
          <div class="flex items-center justify-between border-b border-gray-800 pb-2">
            <h3 class="font-bold text-cyan-300 text-sm">{{ editingId ? 'Edit Site' : 'Add Site' }}</h3>
            <button type="button" @click="showFormModal = false" class="text-gray-400 hover:text-white cursor-pointer">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <div v-if="formError" class="px-2.5 py-1.5 rounded bg-rose-950/60 border border-rose-700/70 text-rose-200 text-[11px]">{{ formError }}</div>
          <div class="space-y-2">
            <div><label class="text-gray-400 block mb-1">App Name</label><input v-model="form.app_name" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="e.g. Billing Portal" /></div>
            <div><label class="text-gray-400 block mb-1">Site URL</label><input v-model="form.site_url" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="https://app.example.com" /></div>
            <div>
              <label class="text-gray-400 block mb-1">Web Server</label>
              <select v-model="form.web_server" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100">
                <option value="nginx">nginx</option>
                <option value="nginx-proxy">nginx-proxy</option>
                <option value="apache2">apache2</option>
                <option value="httpd">httpd</option>
                <option value="caddy">caddy</option>
                <option value="openlitespeed">openlitespeed</option>
              </select>
            </div>
            <div><label class="text-gray-400 block mb-1">Directory Path</label><input v-model="form.root_path" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="/var/www/app/public" /></div>
            <div><label class="text-gray-400 block mb-1">Config File Path (Optional)</label><input v-model="form.config_path" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="/etc/nginx/sites-enabled/app.conf" /></div>
            <div><label class="text-gray-400 block mb-1">Upstream Target (Optional)</label><input v-model="form.upstream_target" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="http://127.0.0.1:3000" /></div>
            <div><label class="text-gray-400 block mb-1">Notes (Optional)</label><input v-model="form.notes" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="Production reverse proxy" /></div>
          </div>
          <div class="flex justify-end gap-2 pt-2 border-t border-gray-800">
            <button type="button" @click="showFormModal = false" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 hover:text-white cursor-pointer">Cancel</button>
            <button type="button" :disabled="saving" @click="submitForm" class="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold cursor-pointer disabled:opacity-40">{{ saving ? 'Saving...' : 'Save' }}</button>
          </div>
        </div>
      </div>

      <div v-if="confirmDeleteTarget" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
        <div class="bg-noc-surface border border-rose-500/50 rounded-xl w-full max-w-sm p-4 space-y-3 font-mono text-xs shadow-2xl">
          <h3 class="font-bold text-rose-300 text-sm">Remove Site</h3>
          <p class="text-gray-300">Remove <strong class="text-white">{{ confirmDeleteTarget.app_name }}</strong> ({{ confirmDeleteTarget.site_url }}) from the site inventory?</p>
          <div class="flex justify-end gap-2 pt-2 border-t border-gray-800">
            <button type="button" @click="confirmDeleteTarget = null" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 hover:text-white cursor-pointer">Cancel</button>
            <button type="button" :disabled="deleting" @click="deleteSite(confirmDeleteTarget)" class="px-3 py-1.5 rounded bg-rose-700 hover:bg-rose-600 text-white font-bold cursor-pointer disabled:opacity-40">{{ deleting ? 'Removing...' : 'Remove' }}</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'
import { useModalEsc } from '../../../utils/useModalEsc'
import NocTablePagination from '../../common/NocTablePagination.vue'

const props = defineProps({
  serverId: { type: [Number, String], required: true },
  isOnline: { type: Boolean, default: true },
  isViewer: { type: Boolean, default: false },
  canManage: { type: Boolean, default: false },
  refreshKey: { type: Number, default: 0 },
})
const emit = defineEmits(['open-file-manager', 'open-vhost', 'sites-loaded', 'sites-changed', 'modal-open-change'])

const sites = ref([])
const loading = ref(false)
const syncing = ref(false)
const saving = ref(false)
const deleting = ref(false)
const search = ref('')
const page = ref(1)
const pageSize = ref(10)
const feedback = ref(null)
const formError = ref('')
const menuSite = ref(null)
const menuStyle = ref({})
const showFormModal = ref(false)
const confirmDeleteTarget = ref(null)
const editingId = ref(null)
const form = ref({ app_name: '', site_url: '', web_server: 'nginx', root_path: '/var/www/', config_path: '', upstream_target: '', notes: '' })

const filteredSites = computed(() => {
  const q = search.value.trim().toLowerCase()
  if (!q) return sites.value
  return sites.value.filter(s => [s.app_name, s.site_url, s.web_server, s.root_path, s.upstream_target].some(v => String(v || '').toLowerCase().includes(q)))
})
const paginatedSites = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filteredSites.value.slice(start, start + pageSize.value)
})

watch(search, () => { page.value = 1 })
watch(() => props.refreshKey, () => { loadSites(false) })
watch([showFormModal, confirmDeleteTarget], ([f, d]) => { emit('modal-open-change', Boolean(f || d)) })

const safeHref = (u) => (/^https?:\/\//i.test(u) ? u : `http://${u}`)
const openExternalUrl = (u) => window.open(safeHref(u), '_blank', 'noopener,noreferrer')

function toggleMenu(site, ev) {
  if (menuSite.value?.id === site.id) { menuSite.value = null; return }
  const rect = ev.currentTarget.getBoundingClientRect()
  const openUp = rect.bottom + 180 > window.innerHeight
  menuStyle.value = {
    position: 'fixed',
    top: openUp ? `${Math.max(8, rect.top - 170)}px` : `${rect.bottom + 4}px`,
    left: `${Math.max(8, rect.right - 176)}px`,
  }
  menuSite.value = site
}

async function loadSites(sync = false) {
  if (sync) syncing.value = true; else loading.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/sites?sync=${sync ? 'true' : 'false'}`)
    sites.value = res.sites || []
    emit('sites-loaded', res)
  } catch (e) {
    feedback.value = { ok: false, msg: e?.message || 'Failed to load sites' }
  } finally {
    loading.value = false; syncing.value = false
  }
}

function openAddModal() {
  editingId.value = null; formError.value = ''
  form.value = { app_name: '', site_url: 'https://', web_server: 'nginx', root_path: '/var/www/', config_path: '', upstream_target: '', notes: '' }
  showFormModal.value = true
}

function openEditModal(site) {
  editingId.value = site.id; formError.value = ''
  form.value = {
    app_name: site.app_name,
    site_url: site.site_url,
    web_server: site.web_server,
    root_path: site.root_path,
    config_path: site.config_path || '',
    upstream_target: site.upstream_target || '',
    notes: site.notes || '',
  }
  showFormModal.value = true
}

async function submitForm() {
  if (!form.value.app_name.trim() || !form.value.site_url.trim() || !form.value.root_path.trim()) {
    formError.value = 'App Name, Site URL, and Directory Path are required.'
    return
  }
  saving.value = true; formError.value = ''
  try {
    const url = editingId.value ? `/api/servers/${props.serverId}/sites/${editingId.value}` : `/api/servers/${props.serverId}/sites`
    await apiFetch(url, { method: editingId.value ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(form.value) })
    showFormModal.value = false
    feedback.value = { ok: true, msg: editingId.value ? 'Site updated.' : 'Site added.' }
    await loadSites(false)
    emit('sites-changed')
  } catch (e) {
    formError.value = e?.message || 'Failed to save site'
  } finally {
    saving.value = false
  }
}

async function deleteSite(site) {
  deleting.value = true
  try {
    await apiFetch(`/api/servers/${props.serverId}/sites/${site.id}`, { method: 'DELETE' })
    confirmDeleteTarget.value = null
    feedback.value = { ok: true, msg: `Removed '${site.app_name}'.` }
    await loadSites(false)
    emit('sites-changed')
  } catch (e) {
    feedback.value = { ok: false, msg: e?.message || 'Failed to delete site' }
    confirmDeleteTarget.value = null
  } finally {
    deleting.value = false
  }
}

useModalEsc(() => showFormModal.value, () => { showFormModal.value = false })
useModalEsc(() => Boolean(confirmDeleteTarget.value), () => { confirmDeleteTarget.value = null })

const closeDropdown = () => { menuSite.value = null }
onMounted(() => { window.addEventListener('click', closeDropdown); loadSites(false) })
onUnmounted(() => window.removeEventListener('click', closeDropdown))
</script>
