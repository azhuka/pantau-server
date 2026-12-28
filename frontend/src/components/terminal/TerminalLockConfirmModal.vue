<template>
  <NocModal
    :open="isOpen"
    :title="t('modal_terminal_lock_title')"
    variant="danger"
    size="md"
    z-index-class="z-[100050]"
    @close="handleClose"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-danger-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
        <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
      </svg>
    </template>

    <div class="space-y-3 text-left">
      <p class="text-noc-text text-xs leading-relaxed">
        {{ t('terminal_lock_desc_1') }}
      </p>
      <p class="text-noc-muted text-[11px] leading-relaxed">
        {{ t('terminal_lock_desc_2') }}
      </p>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="handleClose">
        {{ t('btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton variant="danger" @click="handleConfirm">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
          <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
        </svg>
        <span>{{ t('btn_lock_terminal_confirm') }}</span>
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { useI18n } from '../../i18n'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'

defineProps({
  isOpen: Boolean,
  server: Object
})

const emit = defineEmits(['close', 'confirm'])
const { t } = useI18n()

function handleClose() {
  emit('close')
}

function handleConfirm() {
  emit('confirm')
}
</script>
