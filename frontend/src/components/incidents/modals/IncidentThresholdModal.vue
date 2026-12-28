<template>
  <NocModal
    :open="isOpen"
    :title="t('inc_threshold_modal_title')"
    size="lg"
    :close-label="t('btn_close')"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
      </svg>
    </template>

    <div class="space-y-4">
      <p class="text-xs text-noc-muted leading-relaxed">{{ t('inc_threshold_desc') }}</p>

      <div class="grid grid-cols-2 gap-3 text-xs">
        <div class="bg-noc-void p-3 rounded border border-noc-border space-y-2">
          <div class="text-noc-accent font-bold flex items-center justify-between">
            <span>CPU Thresholds</span>
            <span class="text-[10px] text-noc-muted">%</span>
          </div>
          <div class="space-y-1">
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-warn-text)] text-[11px]">Warning:</span>
              <input v-model.number="form.cpu_warn" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-crit-text)] text-[11px]">Critical:</span>
              <input v-model.number="form.cpu_average" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-danger-text)] text-[11px]">Danger:</span>
              <input v-model.number="form.cpu_danger" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
          </div>
        </div>

        <div class="bg-noc-void p-3 rounded border border-noc-border space-y-2">
          <div class="text-noc-accent font-bold flex items-center justify-between">
            <span>RAM Thresholds</span>
            <span class="text-[10px] text-noc-muted">%</span>
          </div>
          <div class="space-y-1">
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-warn-text)] text-[11px]">Warning:</span>
              <input v-model.number="form.ram_warn" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-crit-text)] text-[11px]">Critical:</span>
              <input v-model.number="form.ram_average" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-danger-text)] text-[11px]">Danger:</span>
              <input v-model.number="form.ram_danger" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
          </div>
        </div>

        <div class="bg-noc-void p-3 rounded border border-noc-border space-y-2">
          <div class="text-noc-accent font-bold flex items-center justify-between">
            <span>Disk Thresholds</span>
            <span class="text-[10px] text-noc-muted">%</span>
          </div>
          <div class="space-y-1">
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-warn-text)] text-[11px]">Warning:</span>
              <input v-model.number="form.disk_warn" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-crit-text)] text-[11px]">Critical:</span>
              <input v-model.number="form.disk_average" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-danger-text)] text-[11px]">Danger:</span>
              <input v-model.number="form.disk_danger" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
          </div>
        </div>

        <div class="bg-noc-void p-3 rounded border border-noc-border space-y-2">
          <div class="text-noc-accent font-bold flex items-center justify-between">
            <span>Swap &amp; SSH</span>
            <span class="text-[10px] text-noc-muted">Rules</span>
          </div>
          <div class="space-y-1">
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-warn-text)] text-[11px]">Swap Warn:</span>
              <input v-model.number="form.swap_warn" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-crit-text)] text-[11px]">Swap Critical:</span>
              <input v-model.number="form.swap_average" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-danger-text)] text-[11px]">Swap Danger:</span>
              <input v-model.number="form.swap_danger" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-warn-text)] text-[11px]">SSH Warn:</span>
              <input v-model.number="form.ssh_fail_warn" type="number" min="1" max="100" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
            <div class="flex items-center justify-between">
              <span class="text-[var(--status-crit-text)] text-[11px]">SSH Critical (&gt; N):</span>
              <input v-model.number="form.ssh_fail_danger" type="number" min="1" max="500" class="w-16 bg-noc-surface border border-noc-border rounded px-1.5 py-0.5 text-right text-xs text-noc-text" />
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton v-if="canEdit" variant="primary" :loading="saving" @click="saveThresholds">
        {{ saving ? (t('saving') || 'Saving...') : t('inc_threshold_save') }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../../i18n'
import { useToast } from '../../../utils/useToast'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const { t } = useI18n()

const props = defineProps({
  isOpen: Boolean,
  thresholds: { type: Object, default: () => ({}) },
  currentUser: { type: Object, default: null }
})

const emit = defineEmits(['close', 'saved'])

const form = ref({
  cpu_warn: 85,
  cpu_average: 90,
  cpu_danger: 95,
  ram_warn: 85,
  ram_average: 90,
  ram_danger: 95,
  disk_warn: 90,
  disk_average: 92.5,
  disk_danger: 95,
  swap_warn: 80,
  swap_average: 86,
  swap_danger: 92,
  ssh_fail_warn: 5,
  ssh_fail_danger: 12
})

const saving = ref(false)
const toast = useToast()

const canEdit = computed(() => Boolean(props.currentUser?.is_master_admin || props.currentUser?.role === 'master_admin'))

watch(() => props.thresholds, (val) => {
  if (val && Object.keys(val).length > 0) {
    form.value = { ...form.value, ...val }
  }
}, { immediate: true })

async function saveThresholds() {
  if (!canEdit.value) return
  for (const prefix of ['cpu', 'ram', 'disk', 'swap']) {
    const w = Number(form.value[`${prefix}_warn`])
    const a = Number(form.value[`${prefix}_average`])
    const d = Number(form.value[`${prefix}_danger`])
    if (!(w <= a && a <= d)) {
      toast.error(`${prefix.toUpperCase()} thresholds must satisfy Warn <= Critical <= Danger`)
      return
    }
  }
  if (Number(form.value.ssh_fail_warn) > Number(form.value.ssh_fail_danger)) {
    toast.error('SSH thresholds must satisfy Warn <= Danger')
    return
  }
  saving.value = true
  try {
    const res = await apiFetch('/api/problems/thresholds', {
      method: 'POST',
      body: JSON.stringify(form.value)
    })
    const data = await res.json()
    if (data.ok) {
      toast.success('Global incident thresholds updated.')
      emit('saved', data.thresholds)
      emit('close')
    } else {
      toast.error(data.detail || 'Failed to save thresholds')
    }
  } catch (err) {
    console.error('Failed to save thresholds:', err)
  } finally {
    saving.value = false
  }
}
</script>
