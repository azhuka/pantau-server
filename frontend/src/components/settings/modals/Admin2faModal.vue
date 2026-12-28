<template>
  <NocModal
    :open="true"
    title="Manage Operator 2FA"
    subtitle="Reset user 2FA"
    variant="warning"
    size="md"
    @close="$emit('close')"
  >
    <div class="space-y-4">
      <div class="p-3 rounded-lg bg-noc-surface border border-noc-border space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-noc-muted">Username:</span>
          <span class="font-bold text-noc-text font-mono">{{ user.username }}</span>
        </div>
        <div class="flex items-center justify-between">
          <span class="text-noc-muted">Role:</span>
          <span class="text-noc-accent font-semibold">{{ user.role }}</span>
        </div>
        <div class="flex items-center justify-between">
          <span class="text-noc-muted">Current 2FA Status:</span>
          <NocBadge :variant="user.totp_enabled ? 'ok' : 'warning'" dot>
            {{ user.totp_enabled ? '2FA Active' : '2FA Disabled' }}
          </NocBadge>
        </div>
      </div>

      <div v-if="user.totp_enabled" class="p-3 rounded-lg bg-[var(--status-warn-bg)] border border-[var(--status-warn-border)] text-[var(--status-warn-text)] text-[11px] leading-relaxed">
        <p class="font-bold mb-1">Master Admin Notice:</p>
        Resetting 2FA will immediately revoke the current TOTP secret key and all backup recovery codes for operator <strong>{{ user.username }}</strong>.
      </div>
      <div v-else class="p-3 rounded-lg bg-noc-surface border border-noc-border text-noc-muted text-[11px]">
        2FA is not enabled for this account.
      </div>

      <div v-if="errorMsg" class="p-2 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)] text-[11px]">
        {{ errorMsg }}
      </div>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        Cancel
      </NocButton>
      <NocButton
        v-if="user.totp_enabled"
        variant="warning"
        :loading="loading"
        @click="handleReset2fa"
      >
        {{ loading ? 'Processing...' : 'Reset 2FA' }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref } from 'vue'
import { confirmAction } from '../../../utils/useToast'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'
import NocBadge from '../../common/NocBadge.vue'

const props = defineProps({
  user: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['close', 'updated'])

const loading = ref(false)
const errorMsg = ref('')

async function handleReset2fa() {
  const ok = await confirmAction({
    title: 'Reset Operator 2FA',
    message: `Are you sure you want to reset and disable 2FA for operator ${props.user.username}?`,
    confirmText: 'Reset 2FA',
    variant: 'danger',
  })
  if (!ok) return
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await apiFetch(`/api/users/${props.user.id}/reset-2fa`, {
      method: 'POST',
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Failed to reset operator 2FA')
    emit('updated')
    emit('close')
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    loading.value = false
  }
}
</script>
