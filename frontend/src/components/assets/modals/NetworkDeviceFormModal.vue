<template>
  <div v-if="isOpen" class="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-noc-surface border border-noc-border rounded-xl w-full max-w-lg shadow-2xl overflow-hidden">
      <div class="px-5 py-3.5 border-b border-noc-border flex items-center justify-between">
        <h3 class="text-sm font-bold text-noc-text uppercase tracking-wider">
          {{ device ? 'Edit Network Device' : 'Add Network Device (Universal SNMP)' }}
        </h3>
        <button type="button" @click="$emit('close')" class="p-1 text-noc-muted hover:text-noc-text cursor-pointer" title="Close" aria-label="Close">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>

      <form @submit.prevent="saveDevice" class="p-5 space-y-3.5 text-xs">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="Friendly label for this router or switch (e.g. Main Office Router)">Device Name *</label>
            <input v-model="form.name" required placeholder="Core Router / Edge Switch" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text outline-none focus:border-cyan-500" />
          </div>
          <div>
            <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="IP address used by Pantau Server to reach this device">IP Address *</label>
            <input v-model="form.ip_address" required placeholder="192.168.1.1" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text font-mono outline-none focus:border-cyan-500" />
          </div>
        </div>

        <div class="grid grid-cols-3 gap-3">
          <div>
            <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="UDP port for SNMP polling (standard is 161)">SNMP Port</label>
            <input v-model.number="form.snmp_port" type="number" min="1" max="65535" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text font-mono outline-none focus:border-cyan-500" />
          </div>
          <div>
            <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="SNMPv2c uses a community password; SNMPv3 uses encrypted username and password">SNMP Version</label>
            <NocSelect
              v-model="form.snmp_version"
              full-width
              size="md"
              aria-label="SNMP Version"
              :options="[
                { value: 'v2c', label: 'SNMPv2c' },
                { value: 'v3', label: 'SNMPv3 (Encrypted)' },
              ]"
            />
          </div>
          <div>
            <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="How often Pantau Server checks this device automatically (minimum 15 seconds)">Poll Interval (s)</label>
            <input v-model.number="form.poll_interval_seconds" type="number" min="15" max="3600" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text font-mono outline-none" />
          </div>
        </div>

        <div v-if="form.snmp_version === 'v2c'">
          <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="Read-only SNMP password configured on your router (must match Winbox IP -> SNMP -> Communities, usually 'public')">Community String (Read-Only)</label>
          <input v-model="form.snmp_community" type="password" :placeholder="device ? '(unchanged)' : 'public'" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text font-mono outline-none focus:border-cyan-500" />
        </div>

        <div v-else class="space-y-3 p-3 rounded-lg bg-noc-void/60 border border-noc-border">
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-noc-sub mb-1 font-semibold">SNMPv3 Username</label>
              <input v-model="form.snmp_v3_user" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text font-mono outline-none" />
            </div>
            <div>
              <label class="block text-noc-sub mb-1 font-semibold">Auth Protocol</label>
              <NocSelect
                v-model="form.snmp_v3_auth_proto"
                full-width
                size="md"
                aria-label="Auth Protocol"
                :options="[
                  { value: 'SHA', label: 'SHA' },
                  { value: 'SHA256', label: 'SHA256' },
                  { value: 'MD5', label: 'MD5' },
                ]"
              />
            </div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-noc-sub mb-1 font-semibold">Auth Password</label>
              <input v-model="form.snmp_v3_auth_pass" type="password" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text font-mono outline-none" />
            </div>
            <div>
              <label class="block text-noc-sub mb-1 font-semibold">Privacy (AES/DES) Pass</label>
              <input v-model="form.snmp_v3_priv_pass" type="password" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text font-mono outline-none" />
            </div>
          </div>
        </div>

        <div>
          <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="IP of your ISP gateway or a reliable internet IP (e.g. 8.8.8.8) to tell if an outage is from the ISP rather than your router">Upstream ISP Gateway IP (Optional)</label>
          <input v-model="form.gateway_ip" placeholder="e.g. 103.x.x.1 or 8.8.8.8 for upstream outage check" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text font-mono outline-none focus:border-cyan-500" />
        </div>

        <div v-if="testResult" class="p-2.5 rounded border text-[11px] font-mono" :class="testResult.ok ? 'bg-emerald-500/10 border-emerald-500/40 text-emerald-300' : 'bg-rose-500/10 border-rose-500/40 text-rose-300'">
          <template v-if="testResult.ok">
            Connected: {{ testResult.vendor }} · {{ testResult.sys_name || 'N/A' }} · {{ testResult.interface_count }} interfaces discovered
          </template>
          <template v-else>Failed: {{ testResult.error }}</template>
        </div>

        <div class="flex items-center justify-between pt-2 border-t border-noc-border">
          <button type="button" @click="testConnection" :disabled="testing" class="px-3 py-1.5 rounded border border-noc-border bg-noc-void hover:border-cyan-500 text-noc-sub hover:text-cyan-300 font-semibold cursor-pointer" title="Verify SNMP connection and preview detected brand and port count before saving">
            {{ testing ? 'Testing SNMP...' : 'Test SNMP' }}
          </button>
          <div class="flex items-center gap-2">
            <button type="button" @click="$emit('close')" class="px-3 py-1.5 rounded border border-noc-border text-noc-muted hover:text-noc-text cursor-pointer">Cancel</button>
            <button type="submit" :disabled="saving" class="px-4 py-1.5 rounded border noc-accent-active font-semibold cursor-pointer" title="Save this device and automatically scan all its network ports">
              {{ saving ? 'Saving...' : 'Save & Discover' }}
            </button>
          </div>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'
import { useToast } from '../../../utils/useToast'
import { useModalEsc } from '../../../utils/useModalEsc'
import NocSelect from '../../common/NocSelect.vue'

const props = defineProps({ isOpen: Boolean, device: { type: Object, default: null } })
const emit = defineEmits(['close', 'saved'])
const toast = useToast()
useModalEsc(() => props.isOpen, () => emit('close'))

const form = ref({})
const testing = ref(false)
const saving = ref(false)
const testResult = ref(null)

watch(() => props.isOpen, (open) => {
  if (!open) return
  testResult.value = null
  const d = props.device
  form.value = {
    name: d?.name || '',
    ip_address: d?.ip_address || '',
    snmp_port: d?.snmp_port || 161,
    snmp_version: d?.snmp_version || 'v2c',
    snmp_community: d ? '' : 'public',
    snmp_v3_user: d?.snmp_v3_user || '',
    snmp_v3_auth_proto: d?.snmp_v3_auth_proto || 'SHA',
    snmp_v3_auth_pass: '',
    snmp_v3_priv_proto: d?.snmp_v3_priv_proto || 'AES',
    snmp_v3_priv_pass: '',
    gateway_ip: d?.gateway_ip || '',
    poll_interval_seconds: d?.poll_interval_seconds || 30,
  }
}, { immediate: true })

async function testConnection() {
  testing.value = true
  testResult.value = null
  try {
    const res = await apiFetch('/api/network-devices/test-adhoc', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form.value),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      testResult.value = { ok: false, error: data.detail || data.error || `HTTP ${res.status}` }
    } else {
      testResult.value = data
    }
  } catch (e) {
    testResult.value = { ok: false, error: e.message }
  } finally {
    testing.value = false
  }
}

async function saveDevice() {
  saving.value = true
  try {
    const url = props.device ? `/api/network-devices/${props.device.id}` : '/api/network-devices'
    const res = await apiFetch(url, {
      method: props.device ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form.value),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Failed to save device')
    toast.success(props.device ? 'Network device updated' : 'Network device added and discovered')
    emit('saved')
    emit('close')
  } catch (e) {
    toast.error(e.message)
  } finally {
    saving.value = false
  }
}
</script>
