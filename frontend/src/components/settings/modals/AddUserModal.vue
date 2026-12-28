<template>
  <NocModal
    :open="true"
    :title="t('settings_modal_add_title') || 'Add User'"
    :subtitle="t('settings_add_user_card_desc') || 'Register daily operator account or viewer.'"
    size="lg"
    @close="$emit('close')"
  >
    <form id="add-user-form" @submit.prevent="handleSubmit" class="space-y-4">
      <div v-if="errorMsg" class="p-2.5 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)] text-[11px]">
        {{ errorMsg }}
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="block text-xs font-semibold text-noc-sub uppercase mb-1">{{ t('settings_col_username') || 'Username' }} *</label>
          <input v-model="form.username" type="text" required minlength="3" maxlength="50" placeholder="e.g. sysops-andi" autocomplete="off" class="w-full bg-noc-void border border-noc-border focus:border-noc-accent rounded px-3 py-2 text-xs text-noc-text outline-none" />
        </div>
        <div>
          <label class="block text-xs font-semibold text-noc-sub uppercase mb-1">{{ t('login_password') || 'Initial Password' }} *</label>
          <input v-model="form.password" type="password" required minlength="8" placeholder="Min. 8 characters" autocomplete="new-password" class="w-full bg-noc-void border border-noc-border focus:border-noc-accent rounded px-3 py-2 text-xs text-noc-text outline-none" />
        </div>
      </div>

      <p class="text-[11px] text-noc-muted">{{ t('settings_pwd_requirement') || 'Min. 8 chars with uppercase, lowercase, and number.' }}</p>

      <div>
        <label class="block text-xs font-semibold text-noc-sub uppercase mb-1">{{ t('settings_col_role') || 'Role / Authority' }} *</label>
        <NocSelect
          v-model="form.role"
          full-width
          size="md"
          :aria-label="t('settings_col_role') || 'Role / Authority'"
          :options="[
            { value: 'operator', label: t('settings_role_operator') || 'Operator (Custom granular permissions)' },
            { value: 'viewer', label: t('settings_role_viewer') || 'Viewer (Read-only monitoring)' },
          ]"
        />
      </div>

      <OperatorPermissionsScopeSection
        v-if="form.role === 'operator'"
        :permissions-meta="permissionsMeta"
        :servers-list="serversList"
        :permissions="form.permissions"
        v-model:scope-type="scopeType"
        v-model:allowed-server-ids="form.allowed_server_ids"
        radio-name="add_modal_scope"
      />
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('settings_btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton type="submit" form="add-user-form" variant="primary" :loading="loading">
        {{ loading ? 'Registering...' : (t('settings_add_user_btn_submit') || 'Register User') }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, reactive, watch } from 'vue'
import { useI18n } from '../../../i18n'
import OperatorPermissionsScopeSection from './OperatorPermissionsScopeSection.vue'
import NocSelect from '../../common/NocSelect.vue'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  permissionsMeta: { type: Object, default: () => ({}) },
  serversList: { type: Array, default: () => [] }
})

const emit = defineEmits(['close', 'created'])
const { t } = useI18n()

const loading = ref(false)
const errorMsg = ref('')
const scopeType = ref('all')

const form = reactive({
  username: '',
  password: '',
  role: 'operator',
  permissions: {},
  allowed_server_ids: []
})

watch(() => props.permissionsMeta, (meta) => {
  if (meta && Object.keys(meta).length > 0) {
    const p = {}
    Object.keys(meta).forEach(k => { p[k] = false })
    form.permissions = p
  }
}, { immediate: true })

watch(scopeType, (val) => {
  if (val === 'all') form.allowed_server_ids = []
})

async function handleSubmit() {
  errorMsg.value = ''
  loading.value = true
  try {
    const payload = {
      username: form.username.trim(),
      password: form.password.trim(),
      role: form.role,
      permissions: form.role === 'operator' ? form.permissions : {},
      allowed_server_ids: form.role === 'operator' && scopeType.value === 'custom' ? form.allowed_server_ids : null
    }
    const res = await apiFetch('/api/users', {
      method: 'POST',
      body: JSON.stringify(payload)
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Failed to register user')
    emit('created', data)
    emit('close')
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    loading.value = false
  }
}
</script>
