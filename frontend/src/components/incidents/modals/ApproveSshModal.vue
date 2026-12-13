<template>
  <div
    v-if="isOpen && (problem || sshTarget)"
    class="fixed inset-0 z-[100020] bg-black/85 flex items-center justify-center p-4 select-none"
  >
    <div class="noc-panel rounded-xl max-w-md w-full p-5 space-y-4 shadow-lg border border-emerald-500/50 bg-noc-surface text-gray-200 font-mono">
      <!-- Header -->
      <div class="flex items-center justify-between border-b border-gray-800 pb-3">
        <div class="flex items-center gap-2 text-emerald-400 font-bold text-xs uppercase tracking-wider">
          <svg class="w-4 h-4 text-emerald-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
            <path d="m9 12 2 2 4-4"/>
          </svg>
          <span>Approve Remote SSH Access</span>
        </div>
        <button @click="$emit('close')" class="text-gray-400 hover:text-white cursor-pointer" title="Close" aria-label="Close">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>

      <p class="text-xs text-gray-400 leading-relaxed">
        Mark this remote SSH connection as authorized so it will no longer trigger an active incident.
      </p>

      <!-- Target Info -->
      <div class="bg-noc-void p-3 rounded border border-gray-800 space-y-1.5 text-xs">
        <div class="flex items-center justify-between">
          <span class="text-gray-400">Host:</span>
          <span class="font-bold text-cyan-300">{{ displayHost }}</span>
        </div>
        <div class="flex items-center justify-between">
          <span class="text-gray-400">SSH User:</span>
          <span class="font-bold text-emerald-300">{{ parsedUser || '-' }}</span>
        </div>
      </div>

      <!-- Source IP / CIDR -->
      <div class="space-y-1 text-xs">
        <label class="text-gray-300 font-bold block">Source IP or Subnet (CIDR)</label>
        <input
          v-model="sourceIp"
          type="text"
          placeholder="e.g. 103.10.20.30 or 103.10.20.0/24"
          class="w-full bg-noc-void border border-gray-700 text-gray-200 rounded p-2 text-xs focus:border-emerald-400 focus:outline-none"
        />
      </div>

      <!-- Approval Scope -->
      <div class="space-y-1.5 text-xs">
        <label class="text-gray-300 font-bold block">Approval Duration</label>
        <div class="grid gap-2" :class="hasSessionContext ? 'grid-cols-3' : 'grid-cols-2'">
          <button
            v-if="hasSessionContext"
            type="button"
            @click="scope = 'session'"
            class="px-2 py-2 rounded border text-center font-bold transition cursor-pointer"
            :class="scope === 'session' ? 'bg-emerald-950/70 border-emerald-500 text-emerald-300' : 'bg-noc-void border-gray-700 text-gray-400 hover:text-gray-200'"
          >
            This Session
          </button>
          <button
            type="button"
            @click="scope = 'temporary'"
            class="px-2 py-2 rounded border text-center font-bold transition cursor-pointer"
            :class="scope === 'temporary' ? 'bg-emerald-950/70 border-emerald-500 text-emerald-300' : 'bg-noc-void border-gray-700 text-gray-400 hover:text-gray-200'"
          >
            Temporary
          </button>
          <button
            type="button"
            @click="scope = 'permanent'"
            class="px-2 py-2 rounded border text-center font-bold transition cursor-pointer"
            :class="scope === 'permanent' ? 'bg-emerald-950/70 border-emerald-500 text-emerald-300' : 'bg-noc-void border-gray-700 text-gray-400 hover:text-gray-200'"
          >
            Permanent
          </button>
        </div>

        <div v-if="scope === 'temporary'" class="pt-1">
          <select
            v-model.number="durationHours"
            class="w-full bg-noc-void border border-gray-700 text-gray-200 rounded p-2 text-xs focus:border-emerald-400 focus:outline-none cursor-pointer"
          >
            <option :value="4">4 Hours</option>
            <option :value="24">24 Hours (1 Day)</option>
            <option :value="168">7 Days</option>
            <option :value="720">30 Days</option>
          </select>
        </div>
      </div>

      <!-- Global Toggle (for global operators/admins when not session-only) -->
      <label
        v-if="canManageGlobal && scope !== 'session'"
        class="flex items-center gap-2 text-xs text-gray-300 cursor-pointer select-none pt-1"
      >
        <input type="checkbox" v-model="globalScope" class="rounded border-gray-600 bg-noc-void text-emerald-500 focus:ring-0" />
        <span>Apply to all assets (Global Trusted IP)</span>
      </label>

      <!-- Reason -->
      <div class="space-y-1 text-xs">
        <label class="text-gray-300 font-bold block">Reason (Optional)</label>
        <input
          v-model="reason"
          type="text"
          placeholder="e.g. Office VPN, Admin workstation, Scheduled maintenance"
          class="w-full bg-noc-void border border-gray-700 text-gray-200 rounded p-2 text-xs focus:border-emerald-400 focus:outline-none"
        />
      </div>

      <!-- Footer -->
      <div class="flex items-center justify-end gap-2 pt-2 border-t border-gray-800 text-xs">
        <button
          type="button"
          @click="$emit('close')"
          class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 hover:text-white font-bold transition cursor-pointer"
        >
          Cancel
        </button>
        <button
          type="button"
          :disabled="submitting || !sourceIp.trim()"
          @click="submitApproval"
          class="px-4 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-bold transition cursor-pointer disabled:opacity-50"
        >
          {{ submitting ? 'Approving...' : 'Approve SSH Access' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { apiJson } from '../../../utils/api'
import { isViewerUser } from '../../../utils/formatters'
import { useModalEsc } from '../../../utils/useModalEsc'
import { useToast } from '../../../utils/useToast'

const toast = useToast()

const props = defineProps({
  isOpen: Boolean,
  problem: { type: Object, default: null },
  sshTarget: { type: Object, default: null },
  currentUser: { type: Object, default: null },
})

const emit = defineEmits(['close', 'approved'])

const sourceIp = ref('')
const scope = ref('temporary')
const durationHours = ref(24)
const globalScope = ref(false)
const reason = ref('')
const submitting = ref(false)

const canManageGlobal = computed(() => {
  const u = props.currentUser
  if (!u) return false
  if (u.is_master_admin || u.role === 'master_admin') return true
  return u.allowed_server_ids == null && (u.permissions?.can_manage_servers === true)
})

const parsedDetails = computed(() => {
  if (props.sshTarget) {
    return {
      user: props.sshTarget.user || '',
      ip: props.sshTarget.sourceIp || '',
      host: props.sshTarget.hostname || (props.sshTarget.serverId ? `Server #${props.sshTarget.serverId}` : 'Host'),
    }
  }
  const p = props.problem
  if (!p) return { user: '', ip: '', host: 'Host' }
  const host = p.hostname || (p.server_id ? `Server #${p.server_id}` : 'Host')
  let ctx = p.context
  if (typeof ctx === 'string') {
    try { ctx = JSON.parse(ctx) } catch { ctx = {} }
  }
  const tech = ctx?.data_teknis || {}
  if (tech.user || tech.source_ip) {
    return { user: tech.user || '', ip: tech.source_ip || '', host }
  }
  const parts = String(p.key || '').split(':')
  return { user: parts[1] || '', ip: parts.slice(3).join(':') || '', host }
})

const parsedUser = computed(() => parsedDetails.value.user)
const displayHost = computed(() => parsedDetails.value.host)
const hasSessionContext = computed(() => Boolean(props.problem?.id || props.sshTarget?.tty))

watch(() => props.isOpen, (open) => {
  if (open) {
    sourceIp.value = parsedDetails.value.ip || ''
    scope.value = 'temporary'
    durationHours.value = 24
    globalScope.value = false
    reason.value = ''
  }
})

useModalEsc(() => props.isOpen, () => emit('close'))

async function submitApproval() {
  if (!props.problem && !props.sshTarget) return
  if (isViewerUser(props.currentUser)) {
    toast.error('Access denied: Viewer accounts cannot approve SSH access.')
    emit('close')
    return
  }
  submitting.value = true
  try {
    const res = props.problem?.id
      ? await apiJson(`/api/problems/${props.problem.id}/approve-ssh`, {
          method: 'POST',
          body: JSON.stringify({
            scope: scope.value,
            duration_hours: durationHours.value,
            global_scope: scope.value !== 'session' && globalScope.value,
            source_ip: sourceIp.value.trim(),
            reason: reason.value.trim(),
          }),
        })
      : await apiJson('/api/trusted-ssh', {
          method: 'POST',
          body: JSON.stringify({
            server_id: scope.value !== 'session' && globalScope.value ? null : props.sshTarget?.serverId,
            ssh_user: parsedUser.value,
            source_ip: sourceIp.value.trim(),
            scope: scope.value,
            tty: scope.value === 'session' ? props.sshTarget?.tty : null,
            duration_hours: scope.value === 'temporary' ? durationHours.value : null,
            reason: reason.value.trim(),
          }),
        })
    toast.success(res.message || 'SSH access approved.')
    emit('approved')
    emit('close')
  } catch (err) {
    toast.error(err.message || 'Failed to approve SSH access.')
  } finally {
    submitting.value = false
  }
}
</script>
