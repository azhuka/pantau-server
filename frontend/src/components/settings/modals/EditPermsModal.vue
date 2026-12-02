<template>
  <div class="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4 overflow-y-auto font-mono">
    <div class="bg-noc-card border border-gray-800 rounded-xl w-full max-w-xl p-5 shadow-2xl my-8 text-xs">
      <!-- Header -->
      <div class="flex items-center justify-between pb-3 border-b border-gray-800 mb-4">
        <div>
          <h3 class="text-sm font-bold text-gray-100 flex items-center gap-2">
            <span class="w-2 h-2 rounded-full bg-cyan-400"></span>
            <span>{{ t('settings_modal_perms_title') || 'Configure Operator Permissions' }}: <strong class="text-cyan-300">{{ user.username }}</strong></span>
          </h3>
          <p class="text-[11px] text-gray-400 mt-0.5">
            {{ t('settings_modal_perms_desc') || 'Manage granular capabilities and asset scoping.' }}
          </p>
        </div>
        <button @click="$emit('close')" class="text-gray-400 hover:text-gray-200 text-sm cursor-pointer">&times;</button>
      </div>

      <form @submit.prevent="handleSubmit" class="space-y-4">
        <div>
          <label class="block text-xs font-medium text-gray-300 mb-1">{{ t('settings_col_role') || 'Role' }}</label>
          <select v-model="form.role" class="w-full bg-noc-card-hover border border-gray-800 text-gray-100 text-xs rounded-lg px-3 py-2 focus:outline-none focus:border-cyan-500 cursor-pointer">
            <option value="operator">{{ t('settings_role_operator') || 'Operator (Custom granular permissions)' }}</option>
            <option value="viewer">{{ t('settings_role_viewer') || 'Viewer (Read-only monitoring)' }}</option>
          </select>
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

        <div v-if="errorMsg" class="p-2 rounded bg-rose-950/80 border border-rose-800 text-rose-300 text-[11px]">
          {{ errorMsg }}
        </div>

        <div class="flex items-center justify-end gap-2 pt-3 border-t border-gray-800">
          <button type="button" @click="$emit('close')" class="px-3 py-1.5 rounded text-gray-400 hover:text-white transition cursor-pointer">{{ t('settings_btn_cancel') || 'Cancel' }}</button>
          <button type="submit" :disabled="loading" :title="loading ? 'Saving permissions...' : 'Save permissions'" class="px-4 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold transition cursor-pointer disabled:opacity-50">
            {{ loading ? 'Saving...' : (t('settings_btn_save') || 'Save Permissions') }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, watch } from 'vue'
import { useModalEsc } from '../../../utils/useModalEsc'
import { useI18n } from '../../../i18n'
import OperatorPermissionsScopeSection from './OperatorPermissionsScopeSection.vue'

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
    const token = localStorage.getItem('pantau_token')
    const payload = {
      role: form.role,
      permissions: form.role === 'operator' ? form.permissions : {},
      allowed_server_ids: form.role === 'operator' && scopeType.value === 'custom' ? form.allowed_server_ids : null
    }
    const res = await fetch(`/api/users/${props.user.id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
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
useModalEsc(() => true, () => emit('close'))
</script>
