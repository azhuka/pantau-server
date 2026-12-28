<template>
  <div class="space-y-4 font-mono text-xs">
    <!-- 1. General Host Configuration -->
    <div class="noc-panel rounded-lg p-4 space-y-4">
      <div class="flex items-center justify-between border-b border-noc-border pb-2.5">
        <div>
          <h3 class="text-sm font-bold text-noc-text uppercase tracking-wider">General Host Settings</h3>
          <p class="text-[11px] text-noc-muted mt-0.5">Edit host identity, inventory group, environment, and recovery behavior.</p>
        </div>
        <button
          v-if="canManage"
          type="button"
          @click="saveGeneral"
          :disabled="savingGeneral"
          class="px-3.5 py-1.5 rounded-md border noc-accent-active hover:brightness-110 font-semibold transition cursor-pointer disabled:opacity-38 disabled:cursor-not-allowed flex items-center gap-1.5"
        >
          <span>{{ savingGeneral ? 'Saving...' : 'Save General' }}</span>
        </button>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <label class="block text-noc-muted font-bold mb-1">Hostname</label>
          <input v-model="generalForm.hostname" :disabled="!canManage" type="text" class="w-full px-3 py-1.5 bg-noc-void border border-noc-border rounded text-noc-text outline-none focus:border-cyan-500 disabled:opacity-50" />
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1">IP Address</label>
          <input v-model="generalForm.ip_address" :disabled="!canManage" type="text" class="w-full px-3 py-1.5 bg-noc-void border border-noc-border rounded text-noc-text outline-none focus:border-cyan-500 disabled:opacity-50" />
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1">Inventory Group</label>
          <input v-model="generalForm.group_name" :disabled="!canManage" type="text" class="w-full px-3 py-1.5 bg-noc-void border border-noc-border rounded text-noc-text outline-none focus:border-cyan-500 disabled:opacity-50" />
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1">Environment</label>
          <NocSelect
            v-model="generalForm.environment"
            :disabled="!canManage"
            disabled-reason="Read-only permission"
            full-width
            size="md"
            aria-label="Environment"
            :options="[
              { value: 'production_core', label: 'Production Core' },
              { value: 'production_standard', label: 'Production Standard' },
              { value: 'non_production', label: 'Non-Production' },
            ]"
          />
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1">Platform Override</label>
          <NocSelect
            v-model="generalForm.platform_override"
            :disabled="!canManage"
            disabled-reason="Read-only permission"
            full-width
            size="md"
            aria-label="Platform Override"
            :options="[
              { value: 'auto', label: 'Auto Detect' },
              { value: 'baremetal', label: 'Baremetal' },
              { value: 'vm', label: 'Virtual Machine (VM)' },
              { value: 'lxc', label: 'LXC Container' },
            ]"
          />
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1">Public Status Label</label>
          <input v-model="generalForm.public_label" :disabled="!canManage" type="text" maxlength="120" placeholder="Optional label (anonymized if empty)" class="w-full px-3 py-1.5 bg-noc-void border border-noc-border rounded text-noc-text outline-none focus:border-cyan-500 disabled:opacity-50" />
        </div>
      </div>

      <label class="flex items-center gap-2 text-noc-sub cursor-pointer pt-1">
        <input type="checkbox" v-model="generalForm.auto_fix_enabled" :disabled="!canManage" class="accent-cyan-500 cursor-pointer" />
        <span>Enable Auto-Fix (automatic service recovery with safety limits)</span>
      </label>

      <!-- Master Admin: Agent API Key -->
      <div v-if="currentUser?.is_master_admin" class="pt-3 border-t border-noc-border/70 space-y-2">
        <div class="flex items-center justify-between gap-2">
          <div>
            <span class="font-bold text-amber-300 uppercase">Agent API Key</span>
            <p class="text-[11px] text-noc-muted">Rotate the authentication key for pantau-agent on this host.</p>
          </div>
          <button
            type="button"
            @click="regenerateKey"
            :disabled="regenerating"
            class="px-3 py-1.5 rounded bg-amber-950/60 hover:bg-amber-900/70 text-amber-300 border border-amber-700/60 font-semibold transition cursor-pointer disabled:opacity-38 disabled:cursor-not-allowed"
          >{{ regenerating ? 'Rotating...' : 'Regenerate API Key' }}</button>
        </div>
        <div v-if="newApiKey" class="p-2.5 rounded bg-emerald-950/50 border border-emerald-700/60 flex items-center justify-between gap-2">
          <code class="text-[11px] text-emerald-300 break-all select-all">{{ newApiKey }}</code>
          <button type="button" @click="copyNewKey" class="px-2 py-1 rounded bg-emerald-800 hover:bg-emerald-700 text-white text-[10px] font-bold shrink-0 cursor-pointer">Copy</button>
        </div>
      </div>
    </div>

    <!-- 2. Per-Host Alert Thresholds -->
    <div class="noc-panel rounded-lg p-4 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-noc-border pb-2.5">
        <div>
          <h3 class="text-sm font-bold text-noc-text uppercase tracking-wider">Per-Host Alert Thresholds</h3>
          <p class="text-[11px] text-noc-muted mt-0.5">Override global incident thresholds for this host. Leave blank to inherit global defaults.</p>
        </div>
        <div v-if="canManage" class="flex items-center gap-2">
          <button
            type="button"
            @click="resetThresholds"
            :disabled="savingThresholds"
            class="px-2.5 py-1.5 rounded-md bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-sub hover:text-noc-text font-semibold transition cursor-pointer disabled:opacity-38"
          >Use Global Defaults</button>
          <button
            type="button"
            @click="saveThresholds"
            :disabled="savingThresholds"
            class="px-3.5 py-1.5 rounded-md border noc-accent-active hover:brightness-110 font-semibold transition cursor-pointer disabled:opacity-38"
          >{{ savingThresholds ? 'Saving...' : 'Save Thresholds' }}</button>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div v-for="grp in thresholdGroups" :key="grp.label" class="p-3 rounded-lg bg-noc-void/60 border border-noc-border space-y-2">
          <div class="font-bold text-noc-text uppercase text-[11px]">{{ grp.label }}</div>
          <div class="grid grid-cols-3 gap-2">
            <div v-for="field in grp.fields" :key="field.key">
              <label class="block text-[10px] text-noc-muted mb-1">{{ field.label }}</label>
              <input
                v-model="thresholdForm[field.key]"
                :disabled="!canManage"
                type="number"
                step="0.5"
                min="0"
                :placeholder="globalDefaults[field.key] !== undefined ? String(globalDefaults[field.key]) : '-'"
                class="w-full px-2 py-1 bg-noc-surface border border-noc-border rounded text-noc-text outline-none focus:border-cyan-500 disabled:opacity-50"
              />
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 3. Reports & Host Actions -->
    <div class="noc-panel rounded-lg p-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h3 class="text-sm font-bold text-noc-text uppercase tracking-wider">Host Report</h3>
        <p class="text-[11px] text-noc-muted mt-0.5">Export a full server diagnostic and compliance report (CSV / PDF).</p>
      </div>
      <button
        type="button"
        @click="$emit('open-report')"
        class="px-3.5 py-1.5 rounded-md bg-noc-void border border-noc-border hover:border-cyan-500 text-cyan-300 font-semibold transition cursor-pointer"
      >Download Report</button>
    </div>

    <div v-if="canDelete" class="noc-panel rounded-lg p-4 border border-rose-800/60 bg-rose-950/15 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h3 class="text-sm font-bold text-rose-300 uppercase tracking-wider">Danger Zone</h3>
        <p class="text-[11px] text-noc-muted mt-0.5">Permanently remove this host and its telemetry history from Pantau Server.</p>
      </div>
      <button
        type="button"
        @click="$emit('delete-server')"
        class="px-3.5 py-1.5 rounded-md bg-rose-950/60 hover:bg-rose-900/80 text-rose-200 border border-rose-700/70 font-semibold transition cursor-pointer"
      >Delete Host</button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { apiFetch } from '../../../utils/api'
import { confirmAction, useToast } from '../../../utils/useToast'
import { copyToClipboard } from '../../../utils/clipboard'
import NocSelect from '../../common/NocSelect.vue'

const props = defineProps({
  server: { type: Object, required: true },
  currentUser: { type: Object, default: null },
  permissions: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['refresh', 'delete-server', 'open-report'])
const toast = useToast()

const canManage = computed(() => Boolean(props.currentUser?.is_master_admin || props.permissions?.can_manage_servers || props.permissions?.can_server_control))
const canDelete = computed(() => Boolean(props.currentUser?.is_master_admin || props.permissions?.can_manage_servers))

const savingGeneral = ref(false)
const savingThresholds = ref(false)
const regenerating = ref(false)
const newApiKey = ref('')
const globalDefaults = ref({})

const generalForm = ref({
  hostname: '', ip_address: '', group_name: '', public_label: '', environment: 'production_core', platform_override: 'auto', auto_fix_enabled: false,
})

const thresholdForm = ref({
  cpu_warn: '', cpu_average: '', cpu_danger: '',
  ram_warn: '', ram_average: '', ram_danger: '',
  disk_warn: '', disk_average: '', disk_danger: '',
  swap_warn: '', swap_average: '', swap_danger: '',
  ssh_fail_warn: '', ssh_fail_danger: '',
})

const thresholdGroups = [
  { label: 'CPU Usage (%)', fields: [{ key: 'cpu_warn', label: 'Warning' }, { key: 'cpu_average', label: 'Average' }, { key: 'cpu_danger', label: 'High' }] },
  { label: 'Memory Usage (%)', fields: [{ key: 'ram_warn', label: 'Warning' }, { key: 'ram_average', label: 'Average' }, { key: 'ram_danger', label: 'High' }] },
  { label: 'Disk Usage (%)', fields: [{ key: 'disk_warn', label: 'Warning' }, { key: 'disk_average', label: 'Average' }, { key: 'disk_danger', label: 'High' }] },
  { label: 'Swap & SSH Brute-Force', fields: [{ key: 'swap_warn', label: 'Swap Warn %' }, { key: 'ssh_fail_warn', label: 'SSH Warn' }, { key: 'ssh_fail_danger', label: 'SSH Average' }] },
]

function syncFromServer(s) {
  if (!s) return
  generalForm.value = {
    hostname: s.hostname || '',
    ip_address: s.ip_address || '',
    group_name: s.group_name || '',
    public_label: s.public_label || '',
    environment: s.environment || 'production_core',
    platform_override: s.platform_override || 'auto',
    auto_fix_enabled: Boolean(s.auto_fix_enabled),
  }
  const custom = s.custom_thresholds || {}
  for (const k of Object.keys(thresholdForm.value)) {
    thresholdForm.value[k] = custom[k] !== undefined && custom[k] !== null ? String(custom[k]) : ''
  }
}

let lastSyncedServerId = null
watch(() => props.server, (s) => {
  if (!s) return
  if (lastSyncedServerId !== s.id) {
    lastSyncedServerId = s.id
    newApiKey.value = ''
    syncFromServer(s)
  }
}, { immediate: true })

onMounted(async () => {
  try {
    const res = await apiFetch('/api/problems/thresholds')
    if (res.ok) {
      const data = await res.json()
      globalDefaults.value = data.thresholds || data.defaults || {}
    }
  } catch {
    // Non-blocking fallback
  }
})

async function saveGeneral() {
  savingGeneral.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.server.id}`, {
      method: 'PUT',
      body: JSON.stringify(generalForm.value),
    })
    const data = await res.json()
    if (res.ok && data.ok) {
      toast.success(data.message || 'Host settings updated')
      emit('refresh')
    } else {
      toast.error(data.detail || 'Failed to update host settings')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error updating host settings')
  } finally {
    savingGeneral.value = false
  }
}

async function saveThresholds() {
  savingThresholds.value = true
  try {
    const payload = {}
    for (const [k, v] of Object.entries(thresholdForm.value)) {
      if (v !== '' && v !== null && v !== undefined) payload[k] = Number(v)
    }
    const res = await apiFetch(`/api/servers/${props.server.id}`, {
      method: 'PUT',
      body: JSON.stringify({ custom_thresholds: Object.keys(payload).length ? payload : null }),
    })
    const data = await res.json()
    if (res.ok && data.ok) {
      toast.success('Per-host thresholds saved')
      emit('refresh')
    } else {
      toast.error(data.detail || 'Failed to save thresholds')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error saving thresholds')
  } finally {
    savingThresholds.value = false
  }
}

async function resetThresholds() {
  for (const k of Object.keys(thresholdForm.value)) thresholdForm.value[k] = ''
  await saveThresholds()
}

async function regenerateKey() {
  const ok = await confirmAction({
    title: 'Regenerate API Key',
    message: `Regenerate API Key for ${props.server.hostname}? The current agent will need the new key.`,
    confirmText: 'Regenerate',
    variant: 'danger',
  })
  if (!ok) return
  regenerating.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.server.id}/regenerate-key`, { method: 'POST' })
    const data = await res.json()
    if (res.ok && data.ok) {
      newApiKey.value = data.api_key
      toast.success('Agent API Key rotated')
    } else {
      toast.error(data.detail || 'Failed to rotate API key')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error rotating API key')
  } finally {
    regenerating.value = false
  }
}

function copyNewKey() {
  if (newApiKey.value) {
    copyToClipboard(newApiKey.value)
    toast.success('API key copied to clipboard')
  }
}
</script>
