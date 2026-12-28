<template>
  <NocModal
    :open="isOpen"
    :title="mode === 'file_manager' ? 'Authorize File Manager' : t('modal_terminal_unlock_title')"
    size="md"
    z-index-class="z-[35000]"
    @close="handleClose"
  >
    <template #icon>
      <svg class="w-4 h-4 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
        <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
      </svg>
    </template>

    <form id="terminal-unlock-form" @submit.prevent="submitUnlock" class="space-y-4 text-left">
      <div v-if="server" class="p-3 rounded bg-noc-surface border border-noc-border leading-relaxed">
        <div class="font-bold text-noc-text mb-1">{{ server.hostname }} ({{ server.ip_address || '-' }})</div>
        <div class="text-[11px] text-noc-muted">{{ mode === 'file_manager' ? 'Confirm your password to authorize Remote File Manager.' : t('terminal_unlock_desc') }}</div>
      </div>

      <div v-if="errorMsg" class="p-2.5 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)] text-[11px] leading-relaxed flex items-center gap-2">
        <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <circle cx="12" cy="12" r="10"/>
          <line x1="12" y1="8" x2="12" y2="12"/>
          <line x1="12" y1="16" x2="12.01" y2="16"/>
        </svg>
        <span>{{ errorMsg }}</span>
      </div>

      <div>
        <label class="block text-noc-sub font-bold mb-1.5">{{ t('terminal_unlock_pwd_label') }}</label>
        <input
          v-model="password"
          type="password"
          required
          autocomplete="current-password"
          class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded text-noc-text focus:outline-none focus:border-noc-accent transition"
          :placeholder="t('terminal_unlock_pwd_placeholder')"
          ref="pwdInputRef"
        />
      </div>

      <div v-if="userHasTotp">
        <label class="block text-noc-sub font-bold mb-1.5">{{ t('terminal_unlock_totp_label') }}</label>
        <input
          v-model="totp"
          type="text"
          maxlength="6"
          inputmode="numeric"
          pattern="[0-9]*"
          class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded text-noc-text font-mono tracking-widest focus:outline-none focus:border-noc-accent transition"
          :placeholder="t('terminal_unlock_totp_placeholder')"
        />
      </div>

      <div>
        <label class="block text-noc-sub font-bold mb-1.5">{{ t('terminal_unlock_duration_label') }}</label>
        <NocSelect
          v-model="duration"
          full-width
          size="md"
          :aria-label="t('terminal_unlock_duration_label')"
          :options="[
            { value: '15', label: t('terminal_15_min') },
            { value: '30', label: t('terminal_30_min') },
            { value: '60', label: t('terminal_60_min') },
          ]"
        />
      </div>

      <div>
        <label class="block text-noc-sub font-bold mb-1.5">{{ t('terminal_unlock_reason_label') }}</label>
        <input
          v-model="reason"
          type="text"
          class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded text-noc-text focus:outline-none focus:border-noc-accent transition"
          :placeholder="t('terminal_unlock_reason_placeholder')"
        />
      </div>
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="handleClose">
        {{ t('btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton
        type="submit"
        form="terminal-unlock-form"
        variant="primary"
        :disabled="!password"
        disabled-reason="Enter your password"
        :loading="submitting"
      >
        <svg v-if="submitting" class="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
        </svg>
        <svg v-else class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
          <path d="M7 11V7a5 5 0 0 1 9.9-1"/>
        </svg>
        <span>{{ mode === 'file_manager' ? 'Authorize File Manager' : t('btn_unlock_terminal') }}</span>
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../utils/api'
import { ref, watch, nextTick } from 'vue'
import { useI18n } from '../../i18n'
import NocSelect from '../common/NocSelect.vue'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'

const props = defineProps({
  isOpen: Boolean,
  mode: {
    type: String,
    default: 'terminal'
  },
  server: {
    type: Object,
    default: null
  },
  userHasTotp: {
    type: Boolean,
    default: false
  },
  defaultReason: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['close', 'unlocked'])
const { t } = useI18n()

const password = ref('')
const totp = ref('')
const duration = ref('15')
const reason = ref('')
const submitting = ref(false)
const errorMsg = ref('')
const pwdInputRef = ref(null)

watch(() => props.isOpen, (newVal) => {
  if (newVal) {
    password.value = ''
    totp.value = ''
    duration.value = '15'
    reason.value = props.defaultReason || ''
    errorMsg.value = ''
    submitting.value = false
    nextTick(() => {
      if (pwdInputRef.value) {
        pwdInputRef.value.focus()
      }
    })
  }
})

function handleClose() {
  emit('close')
}

async function submitUnlock() {
  if (!props.server || !props.server.id) return
  submitting.value = true
  errorMsg.value = ''

  try {
    const endpoint = props.mode === 'file_manager'
      ? `/api/servers/${props.server.id}/files/unlock`
      : `/api/servers/${props.server.id}/terminal/unlock`
    const res = await apiFetch(endpoint, {
      method: 'POST',
      body: JSON.stringify({
        password: password.value,
        totp: totp.value,
        duration_minutes: parseInt(duration.value, 10),
        reason: reason.value
      })
    })

    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }

    if (data && data.ok) {
      emit('unlocked', {
        server: props.server,
        remaining_seconds: data.remaining_seconds
      })
      emit('close')
    } else {
      errorMsg.value = translateError(data?.message || data?.detail)
    }
  } catch (err) {
    errorMsg.value = translateError(err.message)
  } finally {
    submitting.value = false
  }
}

function translateError(msg) {
  if (!msg) return t('terminal_auth_error')
  const str = String(msg)
  if (str.includes('Invalid account password') || str.includes('Invalid password')) {
    return t('terminal_err_invalid_pwd')
  }
  if (str.includes('2FA') || str.includes('TOTP')) {
    return t('terminal_err_invalid_totp')
  }
  if (str.includes('password is required')) {
    return t('terminal_err_pwd_required')
  }
  return str
}
</script>
