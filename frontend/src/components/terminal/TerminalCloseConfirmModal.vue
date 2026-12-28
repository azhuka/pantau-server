<template>
  <NocModal
    :open="isOpen"
    :title="t('modal_terminal_close_title')"
    size="md"
    z-index-class="z-[100050]"
    @close="handleClose"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-warn-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <circle cx="12" cy="12" r="10"/>
        <line x1="12" y1="8" x2="12" y2="12"/>
        <line x1="12" y1="16" x2="12.01" y2="16"/>
      </svg>
    </template>

    <div class="space-y-3 text-left">
      <p class="text-noc-text text-xs leading-relaxed">
        {{ t('terminal_close_desc_1') }}
      </p>
      <p class="text-noc-muted text-[11px] leading-relaxed">
        {{ t('terminal_close_desc_2') }}
      </p>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="handleClose">
        {{ t('btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton variant="primary" @click="handleConfirm">
        {{ t('btn_close_terminal_view') }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { useI18n } from '../../i18n'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'

defineProps({
  isOpen: Boolean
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
