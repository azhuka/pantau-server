<template>
  <NocModal
    :open="isOpen"
    :title="device ? 'Edit Network Device' : 'Add Network Device (Universal SNMP)'"
    size="lg"
    @close="$emit('close')"
  >
    <form id="network-device-form" @submit.prevent="saveDevice" class="space-y-3.5 text-xs">
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="Friendly label for this router or switch (e.g. Main Office Router)">Device Name *</label>
          <input v-model="form.name" required placeholder="Core Router / Edge Switch" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text outline-none focus:border-noc-accent" />
        </div>
        <div>
          <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="IP address used by Pantau Server to reach this device">IP Address *</label>
          <input v-model="form.ip_address" required placeholder="192.168.1.1" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text font-mono outline-none focus:border-noc-accent" />
        </div>
      </div>

      <div class="grid grid-cols-3 gap-3">
        <div>
          <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="UDP port for SNMP polling (standard is 161)">SNMP Port</label>
          <input v-model.number="form.snmp_port" type="number" min="1" max="65535" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text font-mono outline-none focus:border-noc-accent" />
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
        <input v-model="form.snmp_community" type="password" :placeholder="device ? '(unchanged)' : 'public'" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text font-mono outline-none focus:border-noc-accent" />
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

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="block text-noc-sub mb-1 font-semibold cursor-help" title="IP of your ISP gateway or a reliable internet IP (e.g. 8.8.8.8) to tell if an outage is from the ISP rather than your router">Upstream ISP Gateway IP (Optional)</label>
          <input v-model="form.gateway_ip" placeholder="e.g. 103.x.x.1 or 8.8.8.8 for upstream outage check" class="w-full bg-noc-void border border-noc-border rounded px-3 py-2 text-noc-text font-mono outline-none focus:border-noc-accent" />
        </div>
        <div>
          <label class="block text-noc-sub mb-1 font-semibold">Environment</label>
          <NocSelect
            v-model="form.environment"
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
      </div>

      <div v-if="testResult" class="p-2.5 rounded border text-[11px] font-mono" :class="testResult.ok ? 'bg-[var(--status-ok-bg)] border-[var(--status-ok-border)] text-[var(--status-ok-text)]' : 'bg-[var(--status-danger-bg)] border-[var(--status-danger-border)] text-[var(--status-danger-text)]'">
        <template v-if="testResult.ok">
          Connected: {{ testResult.vendor }} · {{ testResult.sys_name || 'N/A' }} · {{ testResult.interface_count }} interfaces discovered
        </template>
        <template v-else>Failed: {{ testResult.error }}</template>
      </div>
    </form>

    <template #footer>
      <div class="w-full flex items-center justify-between gap-2">
        <NocButton
          variant="secondary"
          :loading="testing"
          title="Verify SNMP connection and preview detected brand and port count before saving"
          @click="testConnection"
        >
          {{ testing ? 'Testing SNMP...' : 'Test SNMP' }}
        </NocButton>
        <div class="flex items-center gap-2">
          <NocButton variant="secondary" @click="$emit('close')">Cancel</NocButton>
          <NocButton
            type="submit"
            form="network-device-form"
            variant="primary"
            :loading="saving"
            title="Save this device and automatically scan all its network ports"
          >
            {{ saving ? 'Saving...' : 'Save & Discover' }}
          </NocButton>
        </div>
      </div>
    </template>
  </NocModal>
</template>

<script setup>
import { ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'
import { useToast } from '../../../utils/useToast'
import NocSelect from '../../common/NocSelect.vue'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({ isOpen: Boolean, device: { type: Object, default: null } })
const emit = defineEmits(['close', 'saved'])
const toast = useToast()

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
    environment: d?.environment || 'production_core',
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
