<template>
  <NocModal
    :open="true"
    :title="`${t('settings_modal_perms_title') || 'Configure Operator Permissions'}: ${user.username}`"
    :subtitle="t('settings_modal_perms_desc') || 'Manage granular capabilities and asset scoping.'"
    size="lg"
    @close="$emit('close')"
  >
    <form id="edit-perms-form" @submit.prevent="handleSubmit" class="space-y-4">
      <div>
        <label class="block text-xs font-medium text-noc-sub mb-1">{{ t('settings_col_role') || 'Role' }}</label>
        <NocSelect
          v-model="form.role"
          full-width
          size="md"
          :aria-label="t('settings_col_role') || 'Role'"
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
        radio-name="edit_modal_scope"
      />

      <div v-if="errorMsg" class="p-2 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)] text-[11px]">
        {{ errorMsg }}
      </div>
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('settings_btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton type="submit" form="edit-perms-form" variant="primary" :loading="loading">
        {{ loading ? 'Saving...' : (t('settings_btn_save') || 'Save Permissions') }}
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
  user: { type: Object, required: true },
  permissionsMeta: { type: Object, default: () => ({}) },
  serversList: { type: Array, default: () => [] }
})

const emit = defineEmits(['close', 'updated'])
const { t } = useI18n()

const loading = ref(false)
const errorMsg = ref('')

const scopeType = ref(
  props.user.allowed_server_ids && props.user.allowed_server_ids.length > 0 ? 'custom' : 'all'
)

const form = reactive({
  role: props.user.role || 'operator',
  permissions: { ...(props.user.permissions || {}) },
  allowed_server_ids: [...(props.user.allowed_server_ids || [])]
})

watch(scopeType, (newVal) => {
  if (newVal === 'all') form.allowed_server_ids = []
})

async function handleSubmit() {
  errorMsg.value = ''
  loading.value = true
  try {
    const payload = {
      role: form.role,
      permissions: form.role === 'operator' ? form.permissions : {},
      allowed_server_ids: form.role === 'operator' && scopeType.value === 'custom' ? form.allowed_server_ids : null
    }
    const res = await apiFetch(`/api/users/${props.user.id}`, {
      method: 'PUT',
      body: JSON.stringify(payload)
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Failed to update permissions')
    emit('updated', data)
    emit('close')
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    loading.value = false
  }
}
</script>
