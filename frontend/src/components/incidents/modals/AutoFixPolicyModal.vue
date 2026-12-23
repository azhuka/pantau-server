<template>
  <div v-if="isOpen" class="fixed inset-0 z-70 bg-black/85 flex items-center justify-center p-4 select-none">
    <div class="noc-panel rounded-xl max-w-3xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-noc-border-strong bg-noc-surface text-noc-text overflow-hidden">
      <div class="flex items-center justify-between border-b border-noc-border px-5 py-3.5 shrink-0 bg-noc-surface">
        <div class="flex items-center gap-2 text-noc-accent font-bold text-xs uppercase tracking-wider">
          <svg class="w-4 h-4 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>
          </svg>
          <span>{{ t('inc_autofix_modal_title') }}</span>
        </div>
        <button type="button" @click="$emit('close')" class="p-1.5 text-noc-muted hover:text-noc-text rounded-md hover:bg-noc-card transition-colors cursor-pointer" :title="t('btn_close')" :aria-label="t('btn_close')">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>

      <div class="p-5 space-y-4 overflow-y-auto flex-1">
      <p class="text-xs text-noc-muted leading-relaxed">{{ t('inc_autofix_desc') }}</p>

      <label class="flex items-center justify-between bg-noc-void px-3.5 py-2.5 rounded-lg border border-noc-border cursor-pointer">
        <span class="text-xs font-bold text-noc-text">{{ t('inc_autofix_master_switch') }}</span>
        <input type="checkbox" v-model="form.enabled" class="accent-cyan-500 w-4 h-4" />
      </label>

      <div class="space-y-2 text-xs">
        <div class="text-[11px] font-bold text-noc-accent uppercase tracking-wider">{{ t('inc_autofix_categories') }}</div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div v-for="cat in categoryList" :key="cat.key" class="bg-noc-void p-3 rounded-lg border border-noc-border flex items-center justify-between gap-2">
            <div>
              <div class="font-bold text-gray-200">{{ cat.label }}</div>
              <div class="text-[10px] text-gray-500">{{ cat.hint }}</div>
            </div>
            <NocSelect
              v-model="form.modes[cat.key]"
              class="shrink-0 w-36"
              full-width
              :aria-label="cat.label"
              :options="[
                { value: 'off', label: 'Off' },
                { value: 'suggest', label: 'Suggest (1-Click)' },
                { value: 'auto', label: 'Auto-Execute' },
              ]"
            />
          </div>
        </div>
      </div>

      <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
        <div class="bg-noc-void p-2.5 rounded border border-gray-800 space-y-1">
          <div class="text-[10px] text-gray-400">Max Restarts</div>
          <input v-model.number="form.service_max_attempts" type="number" min="1" max="5" class="w-full bg-gray-900 border border-gray-700 rounded px-2 py-1 text-right text-xs" />
        </div>
        <div class="bg-noc-void p-2.5 rounded border border-gray-800 space-y-1">
          <div class="text-[10px] text-gray-400">Cooldown (s)</div>
          <input v-model.number="form.service_cooldown_seconds" type="number" min="30" max="600" class="w-full bg-gray-900 border border-gray-700 rounded px-2 py-1 text-right text-xs" />
        </div>
        <div class="bg-noc-void p-2.5 rounded border border-gray-800 space-y-1">
          <div class="text-[10px] text-gray-400">SSH Block Min</div>
          <input v-model.number="form.ssh_block_threshold" type="number" min="3" max="100" class="w-full bg-gray-900 border border-gray-700 rounded px-2 py-1 text-right text-xs" />
        </div>
        <div class="bg-noc-void p-2.5 rounded border border-gray-800 space-y-1">
          <div class="text-[10px] text-gray-400">Disk Wait (h)</div>
          <input v-model.number="form.disk_cooldown_hours" type="number" min="1" max="48" class="w-full bg-gray-900 border border-gray-700 rounded px-2 py-1 text-right text-xs" />
        </div>
      </div>

      <div class="space-y-1 text-xs">
        <label class="text-[11px] font-bold text-gray-300 uppercase">{{ t('inc_autofix_whitelist') }}</label>
        <input v-model="whitelistText" type="text" placeholder="e.g. 10.0.0.0/8, 192.168.1.50" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-xs text-gray-200 focus:border-cyan-500 outline-none" />
        <p class="text-[10px] text-gray-500">{{ t('inc_autofix_whitelist_hint') }}</p>
      </div>
      </div>

      <div class="px-5 py-3 border-t border-noc-border flex items-center justify-end gap-2 text-xs shrink-0 bg-noc-surface">
        <button type="button" @click="$emit('close')" class="px-3 py-1.5 rounded-md bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-sub hover:text-noc-text cursor-pointer">{{ t('btn_cancel') }}</button>
        <button type="button" @click="savePolicy" :disabled="saving" class="px-4 py-1.5 rounded-md bg-cyan-600 hover:bg-cyan-500 text-white font-bold cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">
          {{ saving ? t('btn_saving') : t('inc_autofix_save') }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, watch } from 'vue'
import { useI18n } from '../../../i18n'
import { useToast } from '../../../utils/useToast'
import { useModalEsc } from '../../../utils/useModalEsc'
import NocSelect from '../../common/NocSelect.vue'

const { t } = useI18n()
const toast = useToast()

const props = defineProps({
  isOpen: { type: Boolean, default: false },
  policy: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['close', 'saved'])
useModalEsc(() => props.isOpen, () => emit('close'))

const saving = ref(false)
const whitelistText = ref('')
const form = ref({
  enabled: true,
  modes: { service_down: 'auto', failed_logins: 'suggest', disk_usage: 'suggest', agent_outdated: 'auto' },
  service_max_attempts: 2,
  service_cooldown_seconds: 120,
  ssh_block_threshold: 10,
  disk_cooldown_hours: 6,
})

const categoryList = [
  { key: 'service_down', label: 'Service Recovery', hint: 'Non-DB crashed systemd units' },
  { key: 'failed_logins', label: 'SSH Brute-Force', hint: 'Block offending IPs via firewall' },
  { key: 'disk_usage', label: 'Safe Disk Cleanup', hint: 'Journal vacuum, pkg cache, /tmp' },
  { key: 'agent_outdated', label: 'Agent Auto-Update', hint: 'Auto-update agent to server version' },
]

watch(() => props.isOpen, (open) => {
  if (!open) return
  const p = props.policy || {}
  form.value = {
    enabled: p.enabled !== false,
    modes: {
      service_down: p.modes?.service_down || 'auto',
      failed_logins: p.modes?.failed_logins || 'suggest',
      disk_usage: p.modes?.disk_usage || 'suggest',
      agent_outdated: p.modes?.agent_outdated || 'auto',
    },
    service_max_attempts: p.service_max_attempts ?? 2,
    service_cooldown_seconds: p.service_cooldown_seconds ?? 120,
    ssh_block_threshold: p.ssh_block_threshold ?? 10,
    disk_cooldown_hours: p.disk_cooldown_hours ?? 6,
  }
  whitelistText.value = Array.isArray(p.ip_whitelist) ? p.ip_whitelist.join(', ') : ''
})

async function savePolicy() {
  saving.value = true
  try {
    const res = await apiFetch('/api/problems/auto-fix-policy', {
      method: 'POST',
      body: JSON.stringify({ ...form.value, ip_whitelist: whitelistText.value }),
    })
    const data = await res.json()
    if (data.ok) {
      toast.success(data.message || 'Auto-Fix policy saved')
      emit('saved', data.policy)
      emit('close')
    } else {
      toast.error(data.detail || 'Failed to save Auto-Fix policy')
    }
  } catch (err) {
    toast.error(`Error: ${err.message}`)
  } finally {
    saving.value = false
  }
}
</script>
