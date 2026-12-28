<template>
  <NocModal
    :open="isOpen"
    :title="t('modal_inject_key_title')"
    variant="warning"
    size="md"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-warn-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <circle cx="7.5" cy="15.5" r="5.5"/>
        <path d="m21 2-9.6 9.6"/>
        <path d="m15.5 7.5 3 3L22 7l-3-3"/>
      </svg>
    </template>

    <form id="inject-key-form" @submit.prevent="submitKey" class="space-y-4 text-left">
      <div v-if="server" class="p-3 rounded bg-noc-surface border border-noc-border leading-relaxed">
        <div class="font-bold text-noc-text mb-1">{{ server.hostname }} ({{ server.ip_address }})</div>
        <div class="text-[11px] text-noc-muted">{{ t('inject_key_desc') }}</div>
      </div>

      <div>
        <label class="block text-noc-sub font-bold mb-1.5">{{ t('inject_key_password') }}</label>
        <input
          v-model="password"
          type="password"
          required
          autocomplete="current-password"
          class="w-full px-3 py-2 bg-noc-void border border-noc-border rounded text-noc-text focus:outline-none focus:border-noc-accent transition"
          placeholder="••••••••••••"
        />
      </div>
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton
        type="submit"
        form="inject-key-form"
        variant="warning"
        :disabled="!password"
        disabled-reason="Enter your password"
        :loading="submitting"
        :title="t('act_inject_key')"
      >
        <svg v-if="submitting" class="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
        </svg>
        <span>{{ t('act_inject_key') }}</span>
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, watch } from 'vue'
import { useI18n } from '../../../i18n'
import { useToast } from '../../../utils/useToast'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  isOpen: Boolean,
  server: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['close', 'success'])
const { t } = useI18n()
const toast = useToast()

const submitting = ref(false)
const password = ref('')

watch(() => props.isOpen, (open) => {
  if (open) {
    password.value = ''
  }
})

async function submitKey() {
  if (!props.server || !password.value) return
  submitting.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.server.id}/inject-key`, {
      method: 'POST',
      body: JSON.stringify({ password: password.value })
    })
    const data = await res.json()
    if (res.ok && data.ok) {
      emit('success', data.message || 'Key injected')
      emit('close')
    } else {
      toast.error(data.detail || data.error || 'Failed to inject SSH key')
    }
  } catch (err) {
    toast.error('Error: ' + err.message)
  } finally {
    submitting.value = false
  }
}
</script>
