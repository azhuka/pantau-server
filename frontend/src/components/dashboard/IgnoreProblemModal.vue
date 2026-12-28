<template>
  <NocModal
    :open="Boolean(isOpen && problem)"
    :title="t('ipm_title')"
    variant="warning"
    size="md"
    z-index-class="z-[30050]"
    :close-label="t('btn_close')"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-warn-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/><line x1="2" y1="2" x2="22" y2="22"/>
      </svg>
    </template>

    <div v-if="problem" class="space-y-4">
      <div class="space-y-1.5 text-xs">
        <div class="text-noc-muted">{{ t('ipm_target_incident') }}</div>
        <div class="bg-noc-void p-2.5 rounded border border-noc-border text-noc-text">
          <div class="font-bold text-noc-accent">{{ problem.hostname || problem.probe_name || (problem.server_id ? `Server #${problem.server_id}` : 'Endpoint') }}</div>
          <div class="text-xs text-noc-sub mt-0.5 line-clamp-2">{{ formatIncidentMessage(problem, locale) }}</div>
        </div>
      </div>

      <div class="space-y-1.5 text-xs">
        <label class="text-noc-sub font-bold block">{{ t('ipm_duration_label') }}</label>
        <NocSelect
          v-model="duration"
          full-width
          size="md"
          :aria-label="t('ipm_duration_label')"
          :options="[
            { value: 'incident', label: t('ipm_dur_incident') },
            { value: '2h', label: t('ipm_dur_2h') },
            { value: '24h', label: t('ipm_dur_24h') },
            { value: '7d', label: t('ipm_dur_7d') },
            { value: '30d', label: t('ipm_dur_30d') },
            { value: 'permanent', label: t('ipm_dur_permanent') },
          ]"
        />
      </div>

      <div class="space-y-1.5 text-xs">
        <label class="text-noc-sub font-bold block">{{ t('ipm_reason_label') }}</label>
        <textarea
          v-model="reason"
          rows="2"
          :placeholder="t('ipm_reason_placeholder')"
          class="w-full bg-noc-void border border-noc-border text-noc-text rounded p-2 text-xs focus:border-noc-accent focus:outline-none"
        ></textarea>
      </div>
    </div>

    <template #footer>
      <NocButton variant="secondary" :title="t('ipm_btn_cancel_tooltip')" @click="$emit('close')">
        {{ t('ipm_btn_cancel') }}
      </NocButton>
      <NocButton
        variant="warning"
        :loading="submitting"
        :title="t('ipm_btn_submit_tooltip')"
        @click="submitIgnore"
      >
        {{ submitting ? t('ipm_btn_saving') : t('ipm_btn_submit') }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../utils/api'
import { ref, watch } from 'vue'
import { useI18n } from '../../i18n'
import { formatIncidentMessage, isViewerUser } from '../../utils/formatters'
import { useToast } from '../../utils/useToast'
import NocSelect from '../common/NocSelect.vue'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'

const { t, locale } = useI18n()
const toast = useToast()

const props = defineProps({
  isOpen: Boolean,
  problem: { type: Object, default: null },
  currentUser: { type: Object, default: null }
})

const emit = defineEmits(['close', 'ignored'])

const duration = ref('incident')
const reason = ref('')
const submitting = ref(false)

watch(() => props.isOpen, (open) => {
  if (open) {
    duration.value = 'incident'
    reason.value = ''
  }
})

async function submitIgnore() {
  if (!props.problem) return
  if (isViewerUser(props.currentUser)) {
    toast.error('Access denied: Viewer accounts cannot ignore incidents.')
    emit('close')
    return
  }
  submitting.value = true
  try {
    const res = await apiFetch(`/api/problems/${props.problem.id}/ignore`, {
      method: 'POST',
      body: JSON.stringify({
        duration: duration.value,
        reason: reason.value.trim()
      })
    })
    const data = await res.json()
    if (data.ok) {
      emit('ignored', {
        id: props.problem.id,
        duration: duration.value,
        reason: reason.value.trim()
      })
      emit('close')
    } else {
      toast.error(data.detail || 'Failed to ignore incident')
    }
  } catch (err) {
    console.error('Failed to ignore incident:', err)
    toast.error(err?.message || 'Network error ignoring incident')
  } finally {
    submitting.value = false
  }
}
</script>
