<template>
  <NocModal
    :open="isOpen"
    :title="action === 'reboot' ? 'Confirm Reboot' : 'Confirm Power Off'"
    variant="danger"
    size="md"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-danger-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
      </svg>
    </template>

    <template #header-extra>
      <NocBadge variant="danger" dot>
        {{ action === 'reboot' ? 'Service Interruption' : 'Critical Action' }}
      </NocBadge>
    </template>

    <form id="guardrail-form" @submit.prevent="submit" class="space-y-3">
      <div class="text-xs text-noc-text space-y-2">
        <div class="text-noc-muted">Target Host:</div>
        <div class="text-noc-text font-mono font-semibold text-sm bg-noc-void p-2.5 rounded-md border border-noc-border">
          {{ server?.hostname }} ({{ server?.ip_address }})
        </div>
        <div class="text-noc-sub leading-relaxed pt-1">
          {{ action === 'reboot'
            ? 'Reboot the server. Active services and connections will drop until it comes back online.'
            : 'Shut down the server. It cannot be powered back on from here (requires IPMI or hypervisor console).'
          }}
        </div>
      </div>

      <div v-if="errorMsg" class="p-2 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)] text-[11px]">
        {{ errorMsg }}
      </div>

      <div>
        <label class="block text-[11px] text-noc-sub font-bold mb-1">Operator Password</label>
        <input
          v-model="password"
          type="password"
          required
          autocomplete="current-password"
          placeholder="Enter your password"
          class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded-md text-xs text-noc-text focus:outline-none focus:border-noc-accent"
        />
      </div>

      <div v-if="requireTotp">
        <label class="block text-[11px] text-noc-sub font-semibold mb-1">2FA / TOTP Code</label>
        <input
          v-model="totp"
          type="text"
          maxlength="6"
          inputmode="numeric"
          pattern="[0-9]*"
          placeholder="6-digit code"
          class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded-md text-xs text-noc-text font-mono tracking-widest focus:outline-none focus:border-noc-accent"
        />
      </div>
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        Cancel
      </NocButton>
      <NocButton
        type="submit"
        form="guardrail-form"
        :variant="action === 'reboot' ? 'warning' : 'danger'"
        :disabled="!password"
        disabled-reason="Operator password is required"
        :loading="submitting"
      >
        {{ submitting ? 'Executing...' : (action === 'reboot' ? 'Reboot Host' : 'Power Off Host') }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../utils/api'
import { ref, watch } from 'vue'
import { useToast } from '../../utils/useToast'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'
import NocBadge from '../common/NocBadge.vue'

const props = defineProps({
  isOpen: Boolean,
  action: { type: String, default: 'reboot' },
  server: { type: Object, default: null },
  requireTotp: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'executed'])
const toast = useToast()

const password = ref('')
const totp = ref('')
const errorMsg = ref('')
const submitting = ref(false)

watch(() => props.isOpen, (open) => {
  if (open) {
    password.value = ''
    totp.value = ''
    errorMsg.value = ''
    submitting.value = false
  }
})

async function submit() {
  if (submitting.value || !password.value || !props.server?.id) return
  submitting.value = true
  errorMsg.value = ''
  const actionName = props.action === 'reboot' ? 'reboot_host' : 'poweroff_host'
  try {
    const res = await apiFetch(`/api/servers/${props.server.id}/actions`, {
      method: 'POST',
      body: JSON.stringify({
        action: actionName,
        params: {
          password: password.value,
          totp: totp.value || undefined,
        },
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      errorMsg.value = data.detail || `Failed (${res.status})`
      return
    }
    toast.success(data.message || `Command '${actionName}' queued`)
    emit('executed')
    emit('close')
  } catch (err) {
    errorMsg.value = err.message || 'Network error'
  } finally {
    submitting.value = false
  }
}
</script>
