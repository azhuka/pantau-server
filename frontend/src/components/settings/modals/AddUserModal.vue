<template>
  <div class="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4 overflow-y-auto font-mono text-xs">
    <div class="bg-noc-card border border-gray-800 rounded-xl w-full max-w-xl p-5 shadow-2xl my-8 space-y-4">
      <!-- Header -->
      <div class="flex items-center justify-between pb-3 border-b border-gray-800">
        <div>
          <h3 class="text-sm font-bold text-gray-100 flex items-center gap-2">
            <span class="w-2 h-2 rounded-full bg-cyan-400"></span>
            <span>{{ t('settings_modal_add_title') || 'Register New System User' }}</span>
          </h3>
          <p class="text-[11px] text-gray-400 mt-0.5">
            {{ t('settings_add_user_card_desc') || 'Register daily operator account or viewer.' }}
          </p>
        </div>
        <button @click="$emit('close')" class="text-gray-400 hover:text-gray-200 text-sm cursor-pointer">&times;</button>
      </div>

      <div v-if="errorMsg" class="p-2.5 rounded bg-rose-950/80 border border-rose-800 text-rose-300 text-[11px]">
        {{ errorMsg }}
      </div>

      <form @submit.prevent="handleSubmit" class="space-y-4">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label class="block text-xs font-semibold text-gray-300 uppercase mb-1">{{ t('settings_col_username') || 'Username' }} *</label>
            <input v-model="form.username" type="text" required minlength="3" maxlength="50" placeholder="e.g. sysops-andi" autocomplete="off" class="w-full bg-noc-card-hover border border-gray-800 focus:border-cyan-500 rounded px-3 py-2 text-xs text-gray-100 outline-none" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-gray-300 uppercase mb-1">{{ t('login_password') || 'Initial Password' }} *</label>
            <input v-model="form.password" type="password" required minlength="8" placeholder="Min. 8 characters" autocomplete="new-password" class="w-full bg-noc-card-hover border border-gray-800 focus:border-cyan-500 rounded px-3 py-2 text-xs text-gray-100 outline-none" />
          </div>
        </div>

        <p class="text-[10px] text-gray-400">{{ t('settings_pwd_requirement') || 'Min. 8 chars with uppercase, lowercase, and number.' }}</p>

        <div>
          <label class="block text-xs font-semibold text-gray-300 uppercase mb-1">{{ t('settings_col_role') || 'Role / Authority' }} *</label>
          <select v-model="form.role" class="w-full bg-noc-card-hover border border-gray-800 focus:border-cyan-500 rounded px-3 py-2 text-xs text-gray-100 outline-none cursor-pointer">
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
          radio-name="add_modal_scope"
        />

        <div class="flex items-center justify-end gap-2 pt-3 border-t border-gray-800">
          <button type="button" @click="$emit('close')" class="px-3 py-1.5 rounded text-gray-400 hover:text-white transition cursor-pointer">{{ t('settings_btn_cancel') || 'Cancel' }}</button>
          <button type="submit" :disabled="loading" :title="loading ? 'Registering user...' : 'Register new user'" class="px-4 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold transition cursor-pointer disabled:opacity-50 flex items-center gap-1.5">
            <span>{{ loading ? 'Registering...' : (t('settings_add_user_btn_submit') || 'Register User') }}</span>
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
    const token = localStorage.getItem('pantau_token')
    const payload = {
      username: form.username.trim(),
      password: form.password.trim(),
      role: form.role,
      permissions: form.role === 'operator' ? form.permissions : {},
      allowed_server_ids: form.role === 'operator' && scopeType.value === 'custom' ? form.allowed_server_ids : null
    }
    const res = await fetch('/api/users', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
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
useModalEsc(() => true, () => emit('close'))
</script>
