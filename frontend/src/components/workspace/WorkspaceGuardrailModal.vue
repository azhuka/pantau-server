<template>
  <div
    v-if="isOpen"
    class="fixed inset-0 z-60 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 font-mono select-none"
  >
    <div class="hud-tactical-card rounded-xl max-w-md w-full p-5 space-y-4 shadow-2xl border border-rose-500/50">
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>

      <div class="flex items-center justify-between border-b border-rose-500/30 pb-2">
        <div class="flex items-center gap-2 text-rose-400 font-bold text-xs uppercase">
          <svg class="w-4 h-4 text-rose-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
          </svg>
          <span>GUARDRAIL: POWER CONTROL CONFIRMATION</span>
        </div>
        <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-950 text-rose-300 border border-rose-700">
          {{ action === 'reboot' ? 'SERVICE DISRUPTION' : 'CRITICAL IMPACT' }}
        </span>
      </div>

      <form @submit.prevent="submit" class="space-y-3">
        <div class="text-xs text-gray-200 space-y-2">
          <div class="text-gray-400">Target Host:</div>
          <div class="text-cyan-300 font-bold text-sm bg-cyan-950/40 p-2 rounded border border-cyan-800/40">
            {{ server?.hostname }} ({{ server?.ip_address }})
          </div>
          <div class="text-gray-300 leading-relaxed pt-1">
            {{ action === 'reboot'
              ? 'Restart host operating system. All running services and active network connections will be interrupted temporarily until reboot completes.'
              : 'Power off server (Shutdown). Host cannot be powered back on remotely via this dashboard (requires IPMI or hypervisor console access).'
            }}
          </div>
        </div>

        <div v-if="errorMsg" class="p-2 rounded bg-rose-950/60 border border-rose-500/50 text-rose-300 text-[11px]">
          {{ errorMsg }}
        </div>

        <div>
          <label class="block text-[11px] text-gray-300 font-bold mb-1">Operator Password</label>
          <input
            v-model="password"
            type="password"
            required
            autocomplete="current-password"
            placeholder="Enter your password to authorize"
            class="w-full px-3 py-2 bg-[#060a12] border border-cyan-900/70 rounded text-xs text-gray-100 focus:outline-none focus:border-cyan-400"
          />
        </div>

        <div v-if="requireTotp">
          <label class="block text-[11px] text-gray-300 font-bold mb-1">2FA / TOTP Code</label>
          <input
            v-model="totp"
            type="text"
            maxlength="6"
            inputmode="numeric"
            pattern="[0-9]*"
            placeholder="6-digit code"
            class="w-full px-3 py-2 bg-[#060a12] border border-cyan-900/70 rounded text-xs text-gray-100 tracking-widest focus:outline-none focus:border-cyan-400"
          />
        </div>

        <div class="flex items-center justify-end gap-2 pt-2 border-t border-gray-800">
          <button
            type="button"
            @click="$emit('close')"
            class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 hover:text-white text-xs font-bold transition cursor-pointer"
          >
            CANCEL
          </button>
          <button
            type="submit"
            :disabled="submitting || !password"
            class="px-4 py-1.5 rounded text-white text-xs font-bold transition cursor-pointer shadow-lg disabled:opacity-40 disabled:cursor-not-allowed"
            :class="action === 'reboot' ? 'bg-amber-600 hover:bg-amber-500' : 'bg-rose-600 hover:bg-rose-500'"
            :title="!password ? 'Operator password is required' : ''"
          >
            {{ submitting ? 'EXECUTING...' : (action === 'reboot' ? 'EXECUTE REBOOT' : 'EXECUTE POWER OFF') }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useModalEsc } from '../../utils/useModalEsc'
import { useToast } from '../../utils/useToast'

const props = defineProps({
  isOpen: Boolean,
  action: { type: String, default: 'reboot' },
  server: { type: Object, default: null },
  requireTotp: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'executed'])
const toast = useToast()

const password = ref('')
const totp = ref('')
const errorMsg = ref('')
const submitting = ref(false)

watch(() => props.isOpen, (open) => {
  if (open) {
    password.value = ''
    totp.value = ''
    errorMsg.value = ''
    submitting.value = false
  }
})

async function submit() {
  if (submitting.value || !password.value || !props.server?.id) return
  submitting.value = true
  errorMsg.value = ''
  const actionName = props.action === 'reboot' ? 'reboot_host' : 'poweroff_host'
  try {
    const token = localStorage.getItem('pantau_token') || ''
    const res = await fetch(`/api/servers/${props.server.id}/actions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        action: actionName,
        params: {
          password: password.value,
          totp: totp.value || undefined,
        },
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      errorMsg.value = data.detail || `Failed (${res.status})`
      return
    }
    toast.success(data.message || `Command '${actionName}' queued`)
    emit('executed')
    emit('close')
  } catch (err) {
    errorMsg.value = err.message || 'Network error'
  } finally {
    submitting.value = false
  }
}

useModalEsc(() => props.isOpen, () => emit('close'))
</script>
