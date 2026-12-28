<template>
  <NocModal
    :open="true"
    :title="t('settings_recovery_codes_title') || 'Backup Recovery Codes (2FA)'"
    variant="warning"
    size="md"
    @close="$emit('close')"
  >
    <div class="space-y-4">
      <div class="p-3 rounded-lg bg-[var(--status-warn-bg)] border border-[var(--status-warn-border)] text-[var(--status-warn-text)] text-[11px] leading-relaxed">
        <p class="font-bold mb-1">
          {{ t('settings_recovery_notice_bold') || 'Important Security Notice:' }}
        </p>
        <p>
          {{ t('settings_recovery_notice_desc') || 'These backup recovery codes are displayed only once. Each code can only be used once if you lose access to your authenticator app.' }}
        </p>
      </div>

      <div class="grid grid-cols-2 gap-2 p-3 rounded-lg bg-noc-surface border border-noc-border">
        <div
          v-for="(code, idx) in codes"
          :key="idx"
          class="p-2 rounded bg-noc-void border border-noc-border text-center font-mono font-bold text-noc-accent text-sm tracking-wider select-all"
        >
          {{ code }}
        </div>
      </div>

      <div class="flex items-center gap-2 pt-1">
        <NocButton variant="secondary" size="md" class="flex-1" @click="copyAllCodes">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect width="13" height="13" x="9" y="9" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
          <span>{{ copied ? (t('settings_copied') || 'Copied to Clipboard') : (t('settings_copy_all_codes') || 'Copy All Codes') }}</span>
        </NocButton>

        <NocButton variant="primary" size="md" class="flex-1" @click="downloadCodes">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          <span>{{ t('settings_download_txt') || 'Download (.txt)' }}</span>
        </NocButton>
      </div>
    </div>

    <template #footer>
      <NocButton variant="primary" @click="$emit('close')">
        {{ t('settings_done') || 'Done' }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { ref } from 'vue'
import { useI18n } from '../../../i18n'
import { copyToClipboard } from '../../../utils/clipboard'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  codes: { type: Array, default: () => [] }
})

const emit = defineEmits(['close'])
const { t } = useI18n()

const copied = ref(false)

async function copyAllCodes() {
  const text = (props.codes || []).join('\n')
  if (await copyToClipboard(text)) {
    copied.value = true
    setTimeout(() => { copied.value = false }, 3000)
  }
}

function downloadCodes() {
  const text = [
    '=== PANTAU SERVER 2FA RECOVERY CODES ===',
    `Generated at: ${new Date().toISOString()}`,
    'Each code can only be used once for emergency login.',
    '',
    ...(props.codes || [])
  ].join('\n')

  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `pantau-2fa-recovery-codes-${Date.now()}.txt`
  a.click()
  URL.revokeObjectURL(url)
}
</script>
