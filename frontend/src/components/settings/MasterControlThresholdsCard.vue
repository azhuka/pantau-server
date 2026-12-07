<script setup>
import { useI18n } from '../../i18n'

const { t } = useI18n()

defineProps({
  thForm: { type: Object, required: true },
  savingThresholds: { type: Boolean, default: false },
})

const emit = defineEmits(['reset', 'save'])
</script>

<template>
  <div class="p-4 rounded-xl bg-noc-surface border border-cyan-900/40 relative space-y-4">
    <div class="flex items-center justify-between flex-wrap gap-3">
      <div>
        <h3 class="text-xs font-bold text-gray-200 uppercase tracking-widest flex items-center gap-2">
          <span>{{ t('mc_thresholds_title') }}</span>
        </h3>
        <p class="text-xs text-gray-400 font-mono mt-0.5">{{ t('mc_thresholds_subtitle') }}</p>
      </div>

      <div class="flex items-center gap-2">
        <button
          @click="emit('reset')"
          :disabled="savingThresholds"
          title="Reset all thresholds to default values"
          class="px-2.5 py-1 text-xs font-mono font-bold rounded bg-gray-900 hover:bg-gray-800 text-gray-300 border border-gray-700 transition cursor-pointer"
        >
          {{ t('mc_reset_defaults') }}
        </button>
        <button
          @click="emit('save')"
          :disabled="savingThresholds"
          title="Save global incident thresholds"
          class="px-3 py-1 text-xs font-mono font-bold rounded bg-cyan-700 hover:bg-cyan-600 disabled:opacity-50 text-white transition cursor-pointer flex items-center gap-1.5"
        >
          <span>{{ savingThresholds ? t('saving') : t('mc_save_thresholds') }}</span>
        </button>
      </div>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-3 font-mono text-xs">
      <!-- CPU Card -->
      <div class="p-3 rounded-lg bg-noc-card border border-gray-800 space-y-2">
        <div class="font-bold text-gray-200 flex items-center justify-between">
          <span>CPU Processor Load</span>
          <span class="text-[10px] text-cyan-400">Warning ≤ Critical ≤ Danger</span>
        </div>
        <div class="grid grid-cols-3 gap-2">
          <div>
            <label class="text-[10px] text-yellow-400 block font-semibold">Warning (%)</label>
            <input v-model.number="thForm.cpu_warn" type="number" step="0.5" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-orange-400 block font-semibold">Critical (%)</label>
            <input v-model.number="thForm.cpu_average" type="number" step="0.5" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-rose-400 block font-semibold">Danger (%)</label>
            <input v-model.number="thForm.cpu_danger" type="number" step="0.5" class="th-input" />
          </div>
        </div>
      </div>

      <!-- RAM Card -->
      <div class="p-3 rounded-lg bg-noc-card border border-gray-800 space-y-2">
        <div class="font-bold text-gray-200 flex items-center justify-between">
          <span>Memory RAM Usage</span>
          <span class="text-[10px] text-emerald-400">Warning ≤ Critical ≤ Danger</span>
        </div>
        <div class="grid grid-cols-3 gap-2">
          <div>
            <label class="text-[10px] text-yellow-400 block font-semibold">Warning (%)</label>
            <input v-model.number="thForm.ram_warn" type="number" step="0.5" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-orange-400 block font-semibold">Critical (%)</label>
            <input v-model.number="thForm.ram_average" type="number" step="0.5" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-rose-400 block font-semibold">Danger (%)</label>
            <input v-model.number="thForm.ram_danger" type="number" step="0.5" class="th-input" />
          </div>
        </div>
      </div>

      <!-- Disk Card -->
      <div class="p-3 rounded-lg bg-noc-card border border-gray-800 space-y-2">
        <div class="font-bold text-gray-200 flex items-center justify-between">
          <span>Storage Disk Capacity</span>
          <span class="text-[10px] text-purple-400">Warning ≤ Critical ≤ Danger</span>
        </div>
        <div class="grid grid-cols-3 gap-2">
          <div>
            <label class="text-[10px] text-yellow-400 block font-semibold">Warning (%)</label>
            <input v-model.number="thForm.disk_warn" type="number" step="0.5" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-orange-400 block font-semibold">Critical (%)</label>
            <input v-model.number="thForm.disk_average" type="number" step="0.5" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-rose-400 block font-semibold">Danger (%)</label>
            <input v-model.number="thForm.disk_danger" type="number" step="0.5" class="th-input" />
          </div>
        </div>
      </div>

      <!-- Swap & SSH Card -->
      <div class="p-3 rounded-lg bg-noc-card border border-gray-800 space-y-2">
        <div class="font-bold text-gray-200 flex items-center justify-between">
          <span>Swap &amp; SSH Auth Failures</span>
          <span class="text-[10px] text-blue-400">Thresholds</span>
        </div>
        <div class="grid grid-cols-3 gap-2">
          <div>
            <label class="text-[10px] text-yellow-400 block font-semibold">Swap Warn (%)</label>
            <input v-model.number="thForm.swap_warn" type="number" step="0.5" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-orange-400 block font-semibold">Swap Crit (%)</label>
            <input v-model.number="thForm.swap_average" type="number" step="0.5" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-rose-400 block font-semibold">Swap Danger (%)</label>
            <input v-model.number="thForm.swap_danger" type="number" step="0.5" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-yellow-400 block font-semibold">SSH Warn (Att)</label>
            <input v-model.number="thForm.ssh_fail_warn" type="number" step="1" class="th-input" />
          </div>
          <div>
            <label class="text-[10px] text-rose-400 block font-semibold">SSH Danger (Att)</label>
            <input v-model.number="thForm.ssh_fail_danger" type="number" step="1" class="th-input" />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.th-input {
  width: 100%;
  background-color: var(--bg-void, #111827);
  border: 1px solid var(--border-subtle, #1f2937);
  color: var(--text-primary, #f3f4f6);
  font-size: 11px;
  border-radius: 4px;
  padding: 4px 6px;
  margin-top: 2px;
  outline: none;
}
.th-input:focus {
  border-color: #06b6d4;
}
.th-input:focus-visible {
  outline: 2px solid var(--hud-accent, #38bdf8);
  outline-offset: 1px;
}
</style>
