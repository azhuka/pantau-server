<template>
  <NocModal
    :open="Boolean(isOpen && problem)"
    :title="t('inc_ignore_modal_title')"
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
      <p class="text-xs text-noc-muted leading-relaxed">{{ t('inc_ignore_modal_desc') }}</p>

      <div class="bg-noc-void p-2.5 rounded border border-noc-border space-y-1 text-xs">
        <div class="font-bold text-noc-accent flex items-center justify-between gap-2">
          <span class="truncate">{{ problem.hostname || problem.probe_name || (problem.server_id ? `Server #${problem.server_id}` : 'Endpoint') }}</span>
          <NocBadge :variant="severityVariant" dot class="uppercase">
            {{ problem.severity === 'danger' ? 'high' : (problem.severity === 'critical' ? 'average' : problem.severity) }}
          </NocBadge>
        </div>
        <div class="text-noc-sub line-clamp-2 text-[11px]">{{ formatIncidentMessage(problem, locale) }}</div>
      </div>

      <div class="space-y-1.5 text-xs">
        <label class="text-noc-sub font-bold block">{{ t('inc_ignore_dur_label') }}</label>
        <NocSelect
          v-model="duration"
          full-width
          size="md"
          :aria-label="t('inc_ignore_dur_label')"
          :options="[
            { value: '2h', label: t('inc_ignore_dur_2h') },
            { value: '24h', label: t('inc_ignore_dur_24h') },
            { value: '7d', label: t('inc_ignore_dur_7d') },
            { value: '30d', label: t('inc_ignore_dur_30d') },
            { value: 'permanent', label: t('inc_ignore_dur_perm') },
          ]"
        />
      </div>

      <div class="space-y-1.5 text-xs">
        <label class="text-noc-sub font-bold block">{{ t('inc_ignore_reason_label') }}</label>
        <textarea
          v-model="reason"
          rows="2"
          :placeholder="t('inc_ignore_reason_placeholder')"
          class="w-full bg-noc-void border border-noc-border text-noc-text rounded p-2 text-xs focus:border-noc-accent focus:outline-none"
        ></textarea>
      </div>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton
        variant="warning"
        :disabled="!reason.trim()"
        disabled-reason="Enter a reason"
        :loading="submitting"
        @click="submitIgnore"
      >
        {{ submitting ? (t('saving') || 'Saving...') : t('inc_ignore_confirm_btn') }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { computed, ref, watch } from 'vue'
import { useI18n } from '../../../i18n'
import { formatIncidentMessage, isViewerUser } from '../../../utils/formatters'
import { useToast } from '../../../utils/useToast'
import NocSelect from '../../common/NocSelect.vue'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'
import NocBadge from '../../common/NocBadge.vue'

const { t, locale } = useI18n()
const toast = useToast()

const props = defineProps({
  isOpen: Boolean,
  problem: { type: Object, default: null },
  currentUser: { type: Object, default: null }
})

const emit = defineEmits(['close', 'ignored'])

const duration = ref('24h')
const reason = ref('')
const submitting = ref(false)

watch(() => props.isOpen, (open) => {
  if (open) {
    duration.value = '24h'
    reason.value = ''
  }
})

const severityVariant = computed(() => {
  const s = (props.problem?.severity || '').toLowerCase()
  if (s === 'high' || s === 'danger' || s === 'disaster') return 'danger'
  if (s === 'average' || s === 'critical') return 'critical'
  if (s === 'warning') return 'warning'
  if (s === 'info') return 'info'
  return 'neutral'
})

async function submitIgnore() {
  if (!props.problem) return
  if (isViewerUser(props.currentUser)) {
    toast.error('Access denied: Viewer accounts cannot ignore incidents.')
    emit('close')
    return
  }
  if (!reason.value.trim()) {
    toast.warning('Enter a reason.')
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
  } finally {
    submitting.value = false
  }
}
</script>
