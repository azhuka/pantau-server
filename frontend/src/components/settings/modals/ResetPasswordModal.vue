<template>
  <NocModal
    :open="true"
    :title="`${t('settings_modal_reset_title')}: ${user.username}`"
    size="sm"
    variant="warning"
    @close="$emit('close')"
  >
    <form id="reset-password-form" @submit.prevent="handleSubmit" class="space-y-4">
      <div>
        <label class="block text-xs font-medium text-noc-sub mb-1">
          {{ t('settings_pwd_new') }}
        </label>
        <input
          v-model="newPassword"
          type="password"
          required
          minlength="8"
          placeholder="••••••••"
          class="w-full bg-noc-void border border-noc-border text-noc-text text-xs rounded-lg px-3 py-2 font-mono focus:outline-none focus:border-noc-accent"
        />
        <p class="text-[11px] text-noc-muted mt-1">{{ t('settings_pwd_requirement') }}</p>
      </div>

      <div v-if="error" class="p-2 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)] text-xs">
        {{ error }}
      </div>
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('settings_btn_cancel') }}
      </NocButton>
      <NocButton type="submit" form="reset-password-form" variant="warning" :loading="loading">
        {{ loading ? t('login_verifying') : t('settings_btn_reset') }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref } from 'vue'
import { useI18n } from '../../../i18n'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  user: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['close', 'reset'])
const { t } = useI18n()

const newPassword = ref('')
const loading = ref(false)
const error = ref('')

async function handleSubmit() {
  loading.value = true
  error.value = ''
  try {
    const res = await apiFetch(`/api/users/${props.user.id}/reset-password`, {
      method: 'PUT',
      body: JSON.stringify({ new_password: newPassword.value })
    })
    const data = await res.json()
    if (!res.ok) {
      throw new Error(data.detail || 'Failed to reset password')
    }
    emit('reset', data)
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
</script>
