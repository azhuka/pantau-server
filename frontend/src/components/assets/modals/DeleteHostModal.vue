<template>
  <NocModal
    :open="isOpen"
    :title="t('modal_delete_host_title')"
    variant="danger"
    size="md"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-danger-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 6h18"/>
        <path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/>
        <path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>
        <line x1="10" x2="10" y1="11" y2="17"/>
        <line x1="14" x2="14" y1="11" y2="17"/>
      </svg>
    </template>

    <div v-if="server" class="p-3.5 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)] leading-relaxed">
      <div class="font-bold text-noc-text mb-1.5 flex items-center gap-2">
        <svg class="w-4 h-4 text-[var(--status-warn-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/>
          <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
        </svg>
        <span>{{ t('modal_delete_host_confirm') }} <strong class="text-[var(--status-danger-text)]">{{ server.hostname }}</strong> ({{ server.ip_address }})?</span>
      </div>
      <div class="text-[11px] text-noc-sub">{{ t('modal_delete_host_warning') }}</div>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton
        variant="danger"
        :loading="submitting"
        :title="submitting ? 'Deleting host...' : t('act_delete_host')"
        @click="confirmDelete"
      >
        <svg v-if="submitting" class="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
        </svg>
        <span>{{ t('act_delete_host') }}</span>
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref } from 'vue'
import { useI18n } from '../../../i18n'
import { useToast } from '../../../utils/useToast'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const toast = useToast()

const props = defineProps({
  isOpen: Boolean,
  server: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['close', 'deleted'])
const { t } = useI18n()
const submitting = ref(false)

async function confirmDelete() {
  if (!props.server) return
  submitting.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.server.id}`, {
      method: 'DELETE',
    })
    const data = await res.json()
    if (res.ok && data.ok) {
      emit('deleted', data.message || 'Host deleted')
      emit('close')
    } else {
      toast.error(data.detail || data.error || 'Failed to delete host')
    }
  } catch (err) {
    toast.error('Error: ' + err.message)
  } finally {
    submitting.value = false
  }
}
</script>
