<template>
  <NocModal
    :open="true"
    :title="t('settings_modal_edit_self_title') || 'Edit Account Credentials'"
    :subtitle="`${user.username} · ${user.is_master_admin ? 'Master Admin' : user.role}`"
    size="md"
    @close="$emit('close')"
  >
    <form id="edit-self-form" @submit.prevent="handleSubmit" class="space-y-4">
      <div>
        <label class="block text-xs font-medium text-noc-sub mb-1">
          {{ t('settings_col_username') || 'Username' }}
        </label>
        <input
          v-model="form.username"
          type="text"
          required
          minlength="3"
          maxlength="50"
          class="w-full bg-noc-void border border-noc-border text-noc-text text-xs rounded-lg px-3 py-2 focus:outline-none focus:border-noc-accent"
        />
      </div>

      <div>
        <label class="block text-xs font-medium text-noc-sub mb-1">
          {{ t('settings_current_pwd') || 'Current Password' }} <span class="text-[var(--status-danger-text)]">*</span>
        </label>
        <input
          v-model="form.current_password"
          type="password"
          required
          placeholder="Current password"
          class="w-full bg-noc-void border border-noc-border text-noc-text text-xs rounded-lg px-3 py-2 focus:outline-none focus:border-noc-accent"
        />
        <p class="text-[11px] text-noc-muted mt-1">
          {{ t('settings_current_pwd_hint') || 'Required to verify your identity before saving changes.' }}
        </p>
      </div>

      <div class="p-3 rounded-lg bg-noc-surface border border-noc-border space-y-2">
        <div class="flex items-center justify-between flex-wrap gap-1">
          <span class="text-xs font-bold text-noc-sub">
            {{ t('settings_new_pwd') || 'New Password' }} <span class="text-noc-muted font-normal text-[11px]">{{ t('settings_opt_optional') || '(Optional)' }}</span>
          </span>
          <span class="text-[10px] text-noc-muted">
            {{ t('settings_pwd_optional_hint') || 'Leave blank to keep unchanged.' }}
          </span>
        </div>

        <div class="space-y-2">
          <input
            v-model="form.password"
            type="password"
            minlength="8"
            placeholder="New password (optional)"
            class="w-full bg-noc-void border border-noc-border text-noc-text text-xs rounded-lg px-3 py-2 focus:outline-none focus:border-noc-accent"
          />
          <input
            v-model="form.confirm_password"
            type="password"
            minlength="8"
            placeholder="Confirm new password"
            class="w-full bg-noc-void border border-noc-border text-noc-text text-xs rounded-lg px-3 py-2 focus:outline-none focus:border-noc-accent"
          />
        </div>
      </div>

      <div class="p-2.5 rounded bg-[var(--status-warn-bg)] border border-[var(--status-warn-border)] text-[var(--status-warn-text)] text-[11px] leading-relaxed">
        Changing your password signs out all other active sessions.
      </div>

      <div v-if="errorMsg" class="p-2 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)] text-[11px]">
        {{ errorMsg }}
      </div>
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('settings_btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton type="submit" form="edit-self-form" variant="primary" :loading="loading">
        {{ loading ? 'Saving...' : (t('settings_btn_save') || 'Save Changes') }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, reactive } from 'vue'
import { useI18n } from '../../../i18n'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  user: { type: Object, required: true }
})

const emit = defineEmits(['close', 'updated'])
const { t } = useI18n()

const loading = ref(false)
const errorMsg = ref('')

const form = reactive({
  username: props.user.username || '',
  current_password: '',
  password: '',
  confirm_password: ''
})

async function handleSubmit() {
  errorMsg.value = ''

  if (form.password && form.password !== form.confirm_password) {
    errorMsg.value = t('settings_pwd_mismatch') || 'New password and confirmation do not match.'
    return
  }

  loading.value = true
  try {
    const payload = {
      username: form.username.trim(),
      current_password: form.current_password.trim(),
    }
    if (form.password) {
      payload.password = form.password.trim()
      payload.confirm_password = form.confirm_password.trim()
    }

    const res = await apiFetch(`/api/users/${props.user.id}`, {
      method: 'PUT',
      body: JSON.stringify(payload)
    })

    const data = await res.json()
    if (!res.ok) {
      throw new Error(data.detail || 'Failed to update credentials')
    }

    emit('updated', data)
    emit('close')
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    loading.value = false
  }
}
</script>
