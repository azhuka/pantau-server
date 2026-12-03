<template>
  <div class="space-y-3 font-mono text-xs h-full flex flex-col">
    <div class="flex flex-wrap items-center gap-2">
      <select v-model="selectedPath" @change="onSelectConfig" class="bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-200 max-w-md flex-1">
        <option value="">-- Select detected vhost config --</option>
        <option v-for="cf in configFiles" :key="cf.path" :value="cf.path">[{{ cf.web_server }}] {{ cf.path }}</option>
      </select>
      <input v-model="manualPath" type="text" placeholder="/etc/nginx/sites-enabled/site.conf" class="bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-200 w-72" />
      <select v-model="webServer" class="bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-200">
        <option value="nginx">nginx</option>
        <option value="nginx-proxy">nginx-proxy</option>
        <option value="apache2">apache2</option>
        <option value="httpd">httpd</option>
        <option value="caddy">caddy</option>
        <option value="openlitespeed">openlitespeed</option>
      </select>
      <button type="button" :disabled="!isOnline || loading || !manualPath.trim()" @click="loadConfig" class="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-cyan-300 border border-cyan-700/50 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : (!manualPath.trim() ? 'Select or enter a config file path first' : 'Load config file')">
        {{ loading ? 'Loading...' : 'Load' }}
      </button>
    </div>

    <div class="flex flex-wrap items-center justify-between gap-2 bg-noc-void/60 border border-gray-800 rounded-lg px-3 py-2">
      <div class="flex items-center gap-2 min-w-0">
        <span class="text-[11px] text-gray-400 truncate">File: <strong class="text-gray-200">{{ manualPath || 'None selected' }}</strong></span>
        <span v-if="isDirty" class="px-1.5 py-0.5 rounded bg-amber-950/70 border border-amber-600/50 text-amber-300 text-[10px]">Unsaved</span>
      </div>
      <div class="flex items-center gap-2">
        <button type="button" :disabled="!canManage || !isOnline || !manualPath.trim() || saving" @click="saveConfig" class="px-3 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!canManage ? 'Requires Sites management permission' : (!isOnline ? 'Server is offline' : (!manualPath.trim() ? 'Select or load a config file first' : 'Save vhost config (backup saved to /var/backups/pantau-vhost)'))">
          {{ saving ? 'Saving...' : 'Save' }}
        </button>
        <button type="button" :disabled="!isOnline || testing" @click="testConfig" class="px-3 py-1.5 rounded bg-sky-800/80 hover:bg-sky-700 text-sky-100 border border-sky-600/60 font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Run syntax check on host'">
          {{ testing ? 'Testing...' : 'Test Config' }}
        </button>
        <button type="button" :disabled="!canManage || !isOnline || reloading" @click="reloadService('reload')" class="px-3 py-1.5 rounded bg-amber-800/80 hover:bg-amber-700 text-amber-100 border border-amber-600/60 font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!canManage ? 'Requires Sites management permission' : (!isOnline ? 'Server is offline' : 'Gracefully reload web server configuration')">
          {{ reloading ? 'Running...' : 'Reload' }}
        </button>
        <button v-if="!confirmRestart" type="button" :disabled="!canManage || !isOnline || reloading" @click="confirmRestart = true" class="px-3 py-1.5 rounded bg-rose-900/70 hover:bg-rose-800 text-rose-100 border border-rose-600/60 font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!canManage ? 'Requires Sites management permission' : (!isOnline ? 'Server is offline' : 'Restart web server service (brief connection drop)')">
          Restart
        </button>
        <template v-else>
          <button type="button" :disabled="reloading" @click="confirmRestart = false; reloadService('restart')" class="px-2.5 py-1.5 rounded bg-rose-700 hover:bg-rose-600 text-white font-bold cursor-pointer">Confirm Restart</button>
          <button type="button" @click="confirmRestart = false" class="px-2 py-1.5 rounded bg-gray-800 text-gray-300 cursor-pointer">Cancel</button>
        </template>
      </div>
    </div>

    <div v-if="statusBanner" class="rounded-lg border p-2.5 space-y-1" :class="statusBanner.ok ? 'bg-emerald-950/30 border-emerald-700/60 text-emerald-200' : 'bg-rose-950/30 border-rose-700/60 text-rose-200'">
      <div class="flex items-center justify-between">
        <span class="font-bold">{{ statusBanner.title }}</span>
        <button type="button" @click="statusBanner = null" class="text-gray-400 hover:text-white cursor-pointer" title="Dismiss">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
      <pre v-if="statusBanner.output" class="whitespace-pre-wrap text-[11px] bg-noc-void/70 border border-gray-800 rounded p-2 max-h-32 overflow-y-auto text-gray-200">{{ statusBanner.output }}</pre>
    </div>

    <textarea
      v-model="content"
      :readonly="!canManage"
      spellcheck="false"
      placeholder="Select a vhost config file above and click Load..."
      class="flex-1 min-h-[320px] w-full bg-noc-void border border-gray-800 rounded-lg p-3 text-gray-100 font-mono text-xs leading-relaxed focus:outline-none focus:border-cyan-500 resize-none"
    ></textarea>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'

const props = defineProps({
  serverId: { type: [Number, String], required: true },
  isOnline: { type: Boolean, default: true },
  canManage: { type: Boolean, default: false },
  initialSite: { type: Object, default: null },
})

const configFiles = ref([])
const selectedPath = ref('')
const manualPath = ref('')
const webServer = ref('nginx')
const content = ref('')
const loadedContent = ref('')
const loading = ref(false)
const saving = ref(false)
const testing = ref(false)
const reloading = ref(false)
const confirmRestart = ref(false)
const statusBanner = ref(null)

const isDirty = computed(() => content.value !== loadedContent.value)

async function fetchConfigFiles() {
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/sites/vhost/files`)
    configFiles.value = res.config_files || []
  } catch { /* ignore */ }
}

function onSelectConfig() {
  if (!selectedPath.value) {
    manualPath.value = ''
    content.value = ''
    loadedContent.value = ''
    return
  }
  manualPath.value = selectedPath.value
  const found = configFiles.value.find(c => c.path === selectedPath.value)
  if (found?.web_server) webServer.value = found.web_server
  loadConfig()
}

async function loadConfig() {
  const path = manualPath.value.trim()
  if (!path) return
  loading.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/sites/vhost/content?path=${encodeURIComponent(path)}`)
    content.value = res.content || ''
    loadedContent.value = content.value
    statusBanner.value = null
  } catch (e) {
    statusBanner.value = { ok: false, title: 'Failed to load config', output: e?.message || '' }
  } finally {
    loading.value = false
  }
}

async function saveConfig() {
  saving.value = true
  try {
    await apiFetch(`/api/servers/${props.serverId}/sites/vhost/save`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ config_path: manualPath.value.trim(), content: content.value, web_server: webServer.value, make_backup: true }),
    })
    loadedContent.value = content.value
    statusBanner.value = { ok: true, title: 'Vhost config saved. Run "Test Config" before Reload.', output: '' }
  } catch (e) {
    statusBanner.value = { ok: false, title: 'Save failed', output: e?.message || '' }
  } finally {
    saving.value = false
  }
}

async function testConfig() {
  testing.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/sites/webserver/test-config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ web_server: webServer.value }),
    })
    statusBanner.value = { ok: res.ok, title: `Test Config (${res.web_server}): ${res.ok ? 'SYNTAX OK' : 'FAILED'}`, output: res.output }
  } catch (e) {
    statusBanner.value = { ok: false, title: 'Test Config failed', output: e?.message || '' }
  } finally {
    testing.value = false
  }
}

async function reloadService(action) {
  reloading.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/sites/webserver/reload`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ web_server: webServer.value, action }),
    })
    const ok = Boolean(res?.ok)
    statusBanner.value = { ok, title: `${action.toUpperCase()} ${res?.unit || webServer.value}: ${ok ? 'SUCCEEDED' : 'FAILED'}`, output: res?.output || '' }
  } catch (e) {
    statusBanner.value = { ok: false, title: `${action} failed`, output: e?.message || '' }
  } finally {
    reloading.value = false
  }
}

watch(() => props.initialSite, (site) => {
  if (site?.config_path) {
    manualPath.value = site.config_path
    selectedPath.value = site.config_path
    if (site.web_server) webServer.value = site.web_server
    loadConfig()
  }
}, { immediate: true })

onMounted(fetchConfigFiles)
</script>
