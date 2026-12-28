<template>
  <NocModal
    :open="isOpen"
    :title="revealedKey ? `API Key: ${revealedHostname}` : 'Add Server'"
    size="xl"
    z-index-class="z-[100000]"
    @close="closeModal"
  >
    <form v-if="!revealedKey" id="add-host-form" @submit.prevent="submit" class="space-y-3.5 text-xs">
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="block text-noc-muted font-bold mb-1">Hostname *</label>
          <input v-model="form.hostname" required placeholder="e.g. web-prod-01" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text focus:border-noc-accent focus:outline-none" />
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1">IP Address</label>
          <input v-model="form.ip_address" placeholder="e.g. 172.30.1.50" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text focus:border-noc-accent focus:outline-none" />
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="block text-noc-muted font-bold mb-1">Asset Group</label>
          <input v-model="form.group_name" placeholder="e.g. Production, Web, Core" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text focus:border-noc-accent focus:outline-none" />
          <div v-if="existingGroups.length" class="flex flex-wrap items-center gap-1.5 mt-1.5">
            <button
              v-for="grp in existingGroups"
              :key="grp"
              type="button"
              @click="form.group_name = grp"
              class="px-2 py-0.5 rounded-full text-[10px] border transition cursor-pointer"
              :class="form.group_name === grp ? 'bg-noc-accent/15 border-noc-accent text-noc-accent font-bold' : 'bg-noc-surface border-noc-border text-noc-muted hover:text-noc-text'"
            >
              {{ grp }}
            </button>
            <button v-if="form.group_name" type="button" @click="form.group_name = ''" class="text-[10px] text-noc-muted hover:text-noc-text cursor-pointer">Clear</button>
          </div>
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1">Tags (Optional)</label>
          <input v-model="form.tags" placeholder="e.g. web, nginx, primary" class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text focus:border-noc-accent focus:outline-none" />
        </div>
      </div>

      <div>
        <label class="block text-noc-muted font-bold mb-1">Description / Notes</label>
        <textarea v-model="form.notes" rows="2" placeholder="Optional server role, backup schedule, or PIC contact..." class="w-full bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-text focus:border-noc-accent focus:outline-none"></textarea>
      </div>

      <div class="p-3 rounded-lg border border-noc-border bg-noc-surface/60 space-y-3">
        <div class="text-[11px] font-bold uppercase text-noc-accent tracking-wider">Server Policies</div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label class="block text-noc-muted font-bold mb-1">Environment &amp; Criticality</label>
            <NocSelect
              v-model="form.environment"
              full-width
              size="md"
              aria-label="Environment & Criticality"
              :options="[
                { value: 'production_core', label: 'Production Core' },
                { value: 'production_standard', label: 'Production Standard' },
                { value: 'non_production', label: 'Non-Production' },
              ]"
            />
          </div>
          <div>
            <label class="block text-noc-muted font-bold mb-1">Platform Type</label>
            <NocSelect
              v-model="form.platform_override"
              full-width
              size="md"
              aria-label="Platform Type"
              :options="[
                { value: 'auto', label: 'Auto Detect (Agent Report)' },
                { value: 'baremetal', label: 'Physical / Baremetal' },
                { value: 'vm', label: 'Virtual Machine (VM)' },
                { value: 'lxc', label: 'Container (LXC)' },
              ]"
            />
          </div>
        </div>

        <div class="space-y-2 pt-1">
          <label v-if="form.platform_override !== 'baremetal'" class="flex items-center gap-2 text-noc-sub cursor-pointer">
            <input type="checkbox" v-model="form.is_proxmox_ha" class="accent-cyan-500" />
            <span>Protected by Proxmox HA (Disable remote Power Off)</span>
          </label>
          <label class="flex items-center gap-2 text-noc-sub cursor-pointer">
            <input type="checkbox" v-model="form.is_isolated_net" class="accent-cyan-500" />
            <span>Isolated Network (No internet access)</span>
          </label>
          <label class="flex items-center gap-2 text-noc-sub cursor-pointer">
            <input type="checkbox" v-model="form.allow_web_terminal" class="accent-cyan-500" />
            <span>Allow Web Terminal</span>
          </label>
          <label class="flex items-center gap-2 text-noc-sub cursor-pointer">
            <input type="checkbox" v-model="form.auto_fix_enabled" class="accent-cyan-500" />
            <span>Enable Auto-Fix (automatic recovery with safety limits)</span>
          </label>
        </div>
      </div>
    </form>

    <div v-else class="space-y-3.5 text-xs">
      <div class="p-2.5 rounded bg-[var(--status-warn-bg)] border border-[var(--status-warn-border)] text-[var(--status-warn-text)]">
        Copy this API key now: for security reasons, it is displayed only once and cannot be retrieved later.
      </div>

      <div>
        <label class="block text-noc-muted font-bold mb-1">Agent API Key ({{ revealedHostname }})</label>
        <div class="flex gap-2">
          <input :value="revealedKey" readonly class="flex-1 bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-accent select-all" />
          <NocButton variant="secondary" @click="copyText(revealedKey)">Copy</NocButton>
        </div>
      </div>

      <div>
        <label class="block text-noc-muted font-bold mb-1">One-Line Install (Linux)</label>
        <div class="flex gap-2">
          <input :value="installCmd" readonly class="flex-1 bg-noc-void border border-noc-border rounded px-2.5 py-1.5 text-noc-accent font-mono select-all" />
          <NocButton variant="secondary" @click="copyText(installCmd)">Copy</NocButton>
        </div>
        <p class="text-[11px] text-noc-muted mt-1.5">Or run <code class="text-noc-accent">curl -fsSL {{ originUrl }}/install | sudo bash</code> and paste the API key when prompted.</p>
      </div>
    </div>

    <template #footer>
      <template v-if="!revealedKey">
        <NocButton variant="secondary" @click="closeModal">Cancel</NocButton>
        <NocButton type="submit" form="add-host-form" variant="primary" :loading="saving">
          {{ saving ? 'Adding...' : 'Add Server' }}
        </NocButton>
      </template>
      <NocButton v-else variant="primary" @click="closeModal">Done</NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { ref, computed } from 'vue'
import { apiFetch, extractErrorMessage } from '../../../utils/api'
import { useToast } from '../../../utils/useToast'
import { copyToClipboard } from '../../../utils/clipboard'
import NocSelect from '../../common/NocSelect.vue'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  isOpen: { type: Boolean, default: false },
  servers: { type: Array, default: () => [] },
})
const emit = defineEmits(['close', 'created'])
const toast = useToast()

const defaultForm = () => ({
  hostname: '',
  ip_address: '',
  group_name: '',
  tags: '',
  notes: '',
  environment: 'production_core',
  platform_override: 'auto',
  is_proxmox_ha: false,
  is_isolated_net: false,
  allow_web_terminal: true,
  auto_fix_enabled: false,
})

const saving = ref(false)
const revealedKey = ref('')
const revealedHostname = ref('')
const form = ref(defaultForm())
const originUrl = computed(() => window.location.origin)
const installCmd = computed(() => `curl -fsSL ${originUrl.value}/install | sudo bash -s -- --key ${revealedKey.value}`)

const existingGroups = computed(() => {
  const set = new Set()
  for (const s of props.servers || []) {
    const g = (s.group_name || '').trim()
    if (g && g.toLowerCase() !== 'default') set.add(g)
  }
  return Array.from(set).sort()
})

async function submit() {
  saving.value = true
  try {
    const payload = { ...form.value }
    if (payload.platform_override === 'baremetal') payload.is_proxmox_ha = false
    const res = await apiFetch('/api/servers', { method: 'POST', body: JSON.stringify(payload) })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(extractErrorMessage(data, `Failed to register asset (HTTP ${res.status})`))
    revealedKey.value = data.api_key
    revealedHostname.value = data.hostname
    toast.success(data.message)
    emit('created')
  } catch (err) {
    toast.error(err.message)
  } finally {
    saving.value = false
  }
}

async function copyText(txt) {
  if (await copyToClipboard(txt)) {
    toast.success('Copied to clipboard')
  } else {
    toast.error('Failed to copy to clipboard')
  }
}

function closeModal() {
  revealedKey.value = ''
  revealedHostname.value = ''
  form.value = defaultForm()
  emit('close')
}
</script>
