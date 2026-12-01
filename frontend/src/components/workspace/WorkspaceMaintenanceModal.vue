<template>
  <div
    v-if="isOpen"
    class="fixed inset-0 z-[15000] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4 font-mono select-none"
  >
    <div class="bg-[#080d19] border border-cyan-500/50 shadow-[0_20px_50px_rgba(0,0,0,0.9)] rounded-xl w-full max-w-[500px] overflow-hidden">
      <!-- Titlebar -->
      <div class="bg-[#060a14] border-b border-cyan-500/30 px-4 py-3 flex items-center justify-between">
        <div class="flex items-center gap-2 text-amber-400 font-bold text-xs uppercase">
          <svg class="w-4 h-4 text-amber-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>
          </svg>
          <span>{{ t('maint_modal_title') }}</span>
        </div>
        <button
          type="button"
          @click="$emit('close')"
          class="text-gray-400 hover:text-white transition cursor-pointer p-1"
          title="Close (Esc)"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>

      <!-- Body -->
      <div class="p-4 space-y-4 text-xs">
        <p class="text-gray-400 leading-relaxed">
          {{ t('maint_modal_desc') }}
        </p>

        <!-- Current Status Card -->
        <div class="p-3 rounded-lg bg-[#040711] border border-cyan-900/60 space-y-1.5">
          <div class="flex items-center justify-between">
            <span class="text-gray-400">{{ t('maint_status_label') }}</span>
            <span
              v-if="server?.is_maintenance"
              class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded font-bold bg-amber-950/80 text-amber-300 border border-amber-600/60"
            >
              <span class="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse"></span>
              {{ t('maint_active') }}
            </span>
            <span
              v-else
              class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded font-bold bg-emerald-950/80 text-emerald-300 border border-emerald-700/60"
            >
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
              {{ t('maint_inactive') }}
            </span>
          </div>

          <div v-if="server?.maintenance_reason" class="text-[11px] text-gray-300 flex items-center justify-between">
            <span class="text-gray-500">{{ t('maint_reason_label') }}</span>
            <span class="text-cyan-200 font-medium truncate max-w-[280px]" :title="server.maintenance_reason">{{ server.maintenance_reason }}</span>
          </div>

          <div v-if="server?.maintenance_until" class="text-[11px] text-gray-300 flex items-center justify-between">
            <span class="text-gray-500">{{ t('maint_until_label') }}</span>
            <span class="text-amber-200 font-bold">{{ formatMaintenanceDate(server.maintenance_until) }}</span>
          </div>
        </div>

        <!-- Duration Picker -->
        <div>
          <label class="block text-gray-300 font-bold mb-1.5">{{ t('maint_duration_label') }}</label>
          <select
            v-model="durationMinutes"
            class="w-full bg-[#03060f] border border-cyan-900 focus:border-cyan-400 rounded px-3 py-2 text-gray-200 text-xs focus:outline-none transition cursor-pointer"
          >
            <option :value="30">{{ t('maint_dur_30m') }}</option>
            <option :value="60">{{ t('maint_dur_1h') }}</option>
            <option :value="240">{{ t('maint_dur_4h') }}</option>
            <option :value="1440">{{ t('maint_dur_24h') }}</option>
            <option :value="0">{{ t('maint_dur_manual') }}</option>
          </select>
        </div>

        <!-- Reason Input -->
        <div>
          <label class="block text-gray-300 font-bold mb-1.5">{{ t('maint_reason_input_label') }}</label>
          <input
            v-model="reasonInput"
            type="text"
            :placeholder="t('maint_reason_placeholder')"
            class="w-full bg-[#03060f] border border-cyan-900 focus:border-cyan-400 rounded px-3 py-2 text-gray-100 text-xs focus:outline-none transition"
          />
        </div>
      </div>

      <!-- Footer Buttons -->
      <div class="bg-[#060a14] border-t border-cyan-500/20 px-4 py-3 flex items-center justify-between gap-2">
        <div>
          <button
            v-if="server?.is_maintenance"
            type="button"
            @click="submit('disable')"
            :disabled="submitting"
            class="px-3 py-1.5 rounded bg-rose-950/80 hover:bg-rose-900 text-rose-300 border border-rose-800 transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed font-bold flex items-center gap-1.5 shadow"
          >
            <svg v-if="submitting" class="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
            <span>{{ t('maint_btn_disable') }}</span>
          </button>
        </div>

        <div class="flex items-center gap-2">
          <button
            type="button"
            @click="$emit('close')"
            class="px-3 py-1.5 rounded bg-gray-900 text-gray-300 hover:text-white border border-gray-800 transition cursor-pointer font-bold"
          >
            {{ t('btn_close') || 'Close' }}
          </button>
          <button
            type="button"
            @click="submit('enable')"
            :disabled="submitting"
            class="px-3.5 py-1.5 rounded bg-amber-600 hover:bg-amber-500 text-white transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed font-bold flex items-center gap-1.5 shadow-lg"
          >
            <svg v-if="submitting" class="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
            <span>{{ server?.is_maintenance ? t('maint_btn_update') : t('maint_btn_enable') }}</span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useI18n } from '../../i18n'
import { useModalEsc } from '../../utils/useModalEsc'
import { useToast } from '../../utils/useToast'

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
    return new Date(val).toLocaleString()
  } catch {
    return val
  }
}

async function submit(action) {
  if (!props.server?.id || submitting.value) return
  submitting.value = true
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${props.server.id}/maintenance`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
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

useModalEsc(() => props.isOpen, () => emit('close'))
</script>
