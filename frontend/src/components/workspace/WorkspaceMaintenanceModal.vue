<template>
  <NocModal
    :open="isOpen"
    :title="t('maint_modal_title')"
    variant="warning"
    size="md"
    z-index-class="z-[15000]"
    close-label="Close (Esc)"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-warn-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>
      </svg>
    </template>

    <div class="space-y-4">
      <p class="text-noc-muted leading-relaxed">
        {{ t('maint_modal_desc') }}
      </p>

      <div class="p-3 rounded-lg bg-noc-void border border-noc-border space-y-1.5">
        <div class="flex items-center justify-between">
          <span class="text-noc-muted">{{ t('maint_status_label') }}</span>
          <NocBadge :variant="server?.is_maintenance ? 'warning' : 'ok'" dot>
            {{ server?.is_maintenance ? t('maint_active') : t('maint_inactive') }}
          </NocBadge>
        </div>

        <div v-if="server?.maintenance_reason" class="text-[11px] text-noc-sub flex items-center justify-between gap-2">
          <span class="text-noc-muted">{{ t('maint_reason_label') }}</span>
          <span class="text-noc-accent font-medium truncate max-w-[280px]" :title="server.maintenance_reason">{{ server.maintenance_reason }}</span>
        </div>

        <div v-if="server?.maintenance_until" class="text-[11px] text-noc-sub flex items-center justify-between gap-2">
          <span class="text-noc-muted">{{ t('maint_until_label') }}</span>
          <span class="text-[var(--status-warn-text)] font-bold">{{ formatMaintenanceDate(server.maintenance_until) }}</span>
        </div>
      </div>

      <div>
        <label class="block text-noc-sub font-bold mb-1.5">{{ t('maint_duration_label') }}</label>
        <NocSelect
          v-model="durationMinutes"
          full-width
          size="md"
          :aria-label="t('maint_duration_label')"
          :options="[
            { value: 30, label: t('maint_dur_30m') },
            { value: 60, label: t('maint_dur_1h') },
            { value: 240, label: t('maint_dur_4h') },
            { value: 1440, label: t('maint_dur_24h') },
            { value: 0, label: t('maint_dur_manual') },
          ]"
        />
      </div>

      <div>
        <label class="block text-noc-sub font-bold mb-1.5">{{ t('maint_reason_input_label') }}</label>
        <input
          v-model="reasonInput"
          type="text"
          :placeholder="t('maint_reason_placeholder')"
          class="w-full bg-noc-void border border-noc-border focus:border-noc-accent rounded px-3 py-2 text-noc-text text-xs focus:outline-none transition"
        />
      </div>
    </div>

    <template #footer>
      <div class="w-full flex items-center justify-between gap-2">
        <div>
          <NocButton
            v-if="server?.is_maintenance"
            variant="danger"
            :loading="submitting"
            @click="submit('disable')"
          >
            {{ t('maint_btn_disable') }}
          </NocButton>
        </div>
        <div class="flex items-center gap-2">
          <NocButton variant="secondary" @click="$emit('close')">
            {{ t('btn_close') || 'Close' }}
          </NocButton>
          <NocButton
            variant="warning"
            :loading="submitting"
            @click="submit('enable')"
          >
            {{ server?.is_maintenance ? t('maint_btn_update') : t('maint_btn_enable') }}
          </NocButton>
        </div>
      </div>
    </template>
  </NocModal>
</template>

<script setup>
import { parseUtcDate } from '../../utils/formatters'
import { apiFetch } from '../../utils/api'
import { ref, watch } from 'vue'
import { useI18n } from '../../i18n'
import { useToast } from '../../utils/useToast'
import NocSelect from '../common/NocSelect.vue'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'
import NocBadge from '../common/NocBadge.vue'

const { t } = useI18n()
const toast = useToast()

const props = defineProps({
  isOpen: Boolean,
  server: { type: Object, default: null },
})

const emit = defineEmits(['close', 'updated'])

const durationMinutes = ref(60)
const reasonInput = ref('')
const submitting = ref(false)

watch(() => props.isOpen, (open) => {
  if (open) {
    reasonInput.value = props.server?.maintenance_reason || ''
    durationMinutes.value = 60
  }
})

function formatMaintenanceDate(val) {
  if (!val) return '-'
  try {
    return parseUtcDate(val).toLocaleString()
  } catch {
    return val
  }
}

async function submit(action) {
  if (!props.server?.id || submitting.value) return
  submitting.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.server.id}/maintenance`, {
      method: 'POST',
      body: JSON.stringify({
        action,
        duration_minutes: durationMinutes.value,
        reason: reasonInput.value.trim()
      })
    })
    const data = await res.json().catch(() => ({}))
    if (data.ok) {
      emit('updated', data)
      emit('close')
    } else {
      toast.error(data.detail || data.message || 'Operation failed')
    }
  } catch (err) {
    toast.error('Failed to update maintenance mode: ' + err.message)
  } finally {
    submitting.value = false
  }
}
</script>
