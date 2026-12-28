<template>
  <NocModal
    :open="isOpen"
    :title="t('modal_edit_host_title')"
    size="lg"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-warn-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>
        <path d="m15 5 4 4"/>
      </svg>
    </template>

    <form id="edit-host-form" @submit.prevent="saveHost" class="space-y-4 text-left">
      <div>
        <label class="block text-noc-muted font-bold mb-1.5">{{ t('host_field_name') }}</label>
        <input
          v-model="form.hostname"
          type="text"
          required
          class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded text-noc-text focus:outline-none focus:border-noc-accent transition"
        />
      </div>

      <div>
        <label class="block text-noc-muted font-bold mb-1.5">{{ t('host_field_ip') }}</label>
        <input
          v-model="form.ip_address"
          type="text"
          required
          class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded text-noc-text focus:outline-none focus:border-noc-accent transition"
        />
      </div>

      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="block text-noc-muted font-bold mb-1.5">{{ t('host_field_group') }}</label>
          <input
            v-model="form.group_name"
            type="text"
            class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded text-noc-text focus:outline-none focus:border-noc-accent transition"
          />
        </div>
        <div>
          <label class="block text-noc-muted font-bold mb-1.5">{{ t('host_field_environment') }}</label>
          <NocSelect
            v-model="form.environment"
            full-width
            size="md"
            :aria-label="t('host_field_environment')"
            :options="[
              { value: 'production_core', label: 'Production Core' },
              { value: 'production_standard', label: 'Production Standard' },
              { value: 'non_production', label: 'Non-Production' },
            ]"
          />
        </div>
      </div>

      <div>
        <label class="block text-noc-muted font-bold mb-1.5">Public Status Label</label>
        <input
          v-model="form.public_label"
          type="text"
          maxlength="120"
          placeholder="Optional label for public status page (anonymized if empty)"
          class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded text-noc-text focus:outline-none focus:border-noc-accent transition"
        />
      </div>

      <div>
        <label class="block text-noc-muted font-bold mb-1.5">{{ t('host_field_platform') }}</label>
        <NocSelect
          v-model="form.platform_override"
          full-width
          size="md"
          :aria-label="t('host_field_platform')"
          :options="[
            { value: 'auto', label: t('platform_auto') },
            { value: 'baremetal', label: t('platform_baremetal') },
            { value: 'vm', label: t('platform_vm') },
            { value: 'lxc', label: t('platform_lxc') },
          ]"
        />
      </div>

      <label class="flex items-center gap-2 text-xs text-noc-sub cursor-pointer pt-1">
        <input type="checkbox" v-model="form.auto_fix_enabled" class="accent-cyan-500" />
        <span>Enable Auto-Fix (automatic recovery with safety limits)</span>
      </label>

      <div v-if="currentUser?.is_master_admin" class="pt-3 border-t border-noc-border space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-bold text-[var(--status-warn-text)] uppercase">Agent API Key</span>
          <NocButton
            variant="warning"
            :loading="regenerating"
            title="Regenerate Agent API Key"
            @click="regenerateKey"
          >
            {{ regenerating ? 'Rotating...' : 'Regenerate API Key' }}
          </NocButton>
        </div>
        <div v-if="newApiKey" class="space-y-2">
          <div class="p-2.5 rounded bg-[var(--status-ok-bg)] border border-[var(--status-ok-border)] flex items-center justify-between gap-2">
            <code class="text-[11px] text-[var(--status-ok-text)] break-all select-all">{{ newApiKey }}</code>
            <NocButton variant="secondary" @click="copyNewKey">Copy</NocButton>
          </div>
          <div class="p-2.5 rounded bg-noc-void border border-noc-border flex items-center justify-between gap-2">
            <code class="text-[11px] text-noc-accent break-all select-all">{{ installCmd }}</code>
            <NocButton variant="secondary" @click="copyInstallCmd">Copy</NocButton>
          </div>
        </div>
      </div>
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton type="submit" form="edit-host-form" variant="primary" :loading="submitting">
        <svg v-if="submitting" class="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
        </svg>
        <span>{{ t('btn_save') || 'Save' }}</span>
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { computed, ref, watch } from 'vue'
import { useI18n } from '../../../i18n'
import { confirmAction, useToast } from '../../../utils/useToast'
import { copyToClipboard } from '../../../utils/clipboard'
import NocSelect from '../../common/NocSelect.vue'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const toast = useToast()

const props = defineProps({
  isOpen: Boolean,
  server: {
    type: Object,
    default: null
  },
  currentUser: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['close', 'updated'])
const { t } = useI18n()

const submitting = ref(false)
const regenerating = ref(false)
const newApiKey = ref('')
const installCmd = computed(() => `curl -fsSL ${window.location.origin}/install | sudo bash -s -- --key ${newApiKey.value}`)
const form = ref({
  hostname: '', ip_address: '', group_name: '', public_label: '', environment: 'production_core', platform_override: 'auto', auto_fix_enabled: false
})

function syncFormFromServer(s) {
  newApiKey.value = ''
  if (!s) return
  form.value = {
    hostname: s.hostname || '', ip_address: s.ip_address || '', group_name: s.group_name || '',
    public_label: s.public_label || '', environment: s.environment || 'production_core', platform_override: s.platform_override || 'auto',
    auto_fix_enabled: Boolean(s.auto_fix_enabled ?? s.auto_heal_enabled)
  }
}

watch([() => props.isOpen, () => props.server?.id], ([open, newId], [wasOpen, oldId] = []) => {
  if (open && props.server && (!wasOpen || newId !== oldId)) syncFormFromServer(props.server)
}, { immediate: true })

async function saveHost() {
  if (!props.server) return
  submitting.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.server.id}`, {
      method: 'PUT',
      body: JSON.stringify(form.value)
    })
    const data = await res.json()
    if (res.ok && data.ok) {
      emit('updated', data.message || 'Host updated')
      emit('close')
    } else {
      toast.error(data.detail || data.error || 'Failed to update host')
    }
  } catch (err) {
    toast.error('Error: ' + err.message)
  } finally {
    submitting.value = false
  }
}

async function regenerateKey() {
  if (!props.server?.id) return
  const ok = await confirmAction({
    title: 'Regenerate Agent API Key',
    message: `Rotate API key for ${props.server.hostname}? The existing key will stop working immediately.`,
    variant: 'danger',
  })
  if (!ok) return
  regenerating.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.server.id}/regenerate-key`, {
      method: 'POST',
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Failed to regenerate API key')
    newApiKey.value = data.api_key
    toast.success('API key rotated. Copy it now. It is shown only once.')
  } catch (err) {
    toast.error(err.message)
  } finally {
    regenerating.value = false
  }
}

async function copyNewKey() {
  if (!newApiKey.value) return
  if (await copyToClipboard(newApiKey.value)) {
    toast.success('API key copied to clipboard')
  } else {
    toast.error('Failed to copy API key')
  }
}

async function copyInstallCmd() {
  if (!newApiKey.value) return
  if (await copyToClipboard(installCmd.value)) {
    toast.success('Install command copied to clipboard')
  } else {
    toast.error('Failed to copy install command')
  }
}
</script>
