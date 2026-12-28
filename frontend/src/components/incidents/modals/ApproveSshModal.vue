<template>
  <NocModal
    :open="Boolean(isOpen && (problem || sshTarget))"
    title="Approve Remote SSH Access"
    size="md"
    z-index-class="z-[100020]"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-[var(--status-ok-text)] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
        <path d="m9 12 2 2 4-4"/>
      </svg>
    </template>

    <div class="space-y-4">
      <p class="text-xs text-noc-muted leading-relaxed">
        Mark this remote SSH connection as authorized so it will no longer trigger an active incident.
      </p>

      <div class="bg-noc-void p-3 rounded border border-noc-border space-y-1.5 text-xs">
        <div class="flex items-center justify-between">
          <span class="text-noc-muted">Host:</span>
          <span class="font-bold text-noc-accent">{{ displayHost }}</span>
        </div>
        <div class="flex items-center justify-between">
          <span class="text-noc-muted">SSH User:</span>
          <span class="font-bold text-[var(--status-ok-text)]">{{ parsedUser || '-' }}</span>
        </div>
      </div>

      <div class="space-y-1 text-xs">
        <label class="text-noc-sub font-bold block">Source IP or Subnet (CIDR)</label>
        <input
          v-model="sourceIp"
          type="text"
          placeholder="e.g. 103.10.20.30 or 103.10.20.0/24"
          class="w-full bg-noc-void border border-noc-border text-noc-text rounded p-2 text-xs focus:border-noc-accent focus:outline-none"
        />
      </div>

      <div class="space-y-1.5 text-xs">
        <label class="text-noc-sub font-bold block">Approval Duration</label>
        <div class="grid gap-2" :class="hasSessionContext ? 'grid-cols-3' : 'grid-cols-2'">
          <button
            v-if="hasSessionContext"
            type="button"
            @click="scope = 'session'"
            class="px-2 py-2 rounded border text-center font-bold transition cursor-pointer"
            :class="scope === 'session' ? 'bg-[var(--status-ok-bg)] border-[var(--status-ok-border)] text-[var(--status-ok-text)]' : 'bg-noc-void border-noc-border text-noc-muted hover:text-noc-text'"
          >
            This Session
          </button>
          <button
            type="button"
            @click="scope = 'temporary'"
            class="px-2 py-2 rounded border text-center font-bold transition cursor-pointer"
            :class="scope === 'temporary' ? 'bg-[var(--status-ok-bg)] border-[var(--status-ok-border)] text-[var(--status-ok-text)]' : 'bg-noc-void border-noc-border text-noc-muted hover:text-noc-text'"
          >
            Temporary
          </button>
          <button
            type="button"
            @click="scope = 'permanent'"
            class="px-2 py-2 rounded border text-center font-bold transition cursor-pointer"
            :class="scope === 'permanent' ? 'bg-[var(--status-ok-bg)] border-[var(--status-ok-border)] text-[var(--status-ok-text)]' : 'bg-noc-void border-noc-border text-noc-muted hover:text-noc-text'"
          >
            Permanent
          </button>
        </div>

        <div v-if="scope === 'temporary'" class="pt-1">
          <NocSelect
            v-model="durationHours"
            full-width
            size="md"
            aria-label="Trust Duration"
            :options="[
              { value: 4, label: '4 Hours' },
              { value: 24, label: '24 Hours (1 Day)' },
              { value: 168, label: '7 Days' },
              { value: 720, label: '30 Days' },
            ]"
          />
        </div>
      </div>

      <label
        v-if="canManageGlobal && scope !== 'session'"
        class="flex items-center gap-2 text-xs text-noc-sub cursor-pointer select-none pt-1"
      >
        <input type="checkbox" v-model="globalScope" class="rounded border-noc-border bg-noc-void accent-emerald-500 focus:ring-0" />
        <span>Apply to all assets (Global Trusted IP)</span>
      </label>

      <div class="space-y-1 text-xs">
        <label class="text-noc-sub font-bold block">Reason (Optional)</label>
        <input
          v-model="reason"
          type="text"
          placeholder="e.g. Office VPN, Admin workstation, Scheduled maintenance"
          class="w-full bg-noc-void border border-noc-border text-noc-text rounded p-2 text-xs focus:border-noc-accent focus:outline-none"
        />
      </div>
    </div>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        Cancel
      </NocButton>
      <NocButton
        variant="primary"
        :disabled="!sourceIp.trim()"
        disabled-reason="Enter a source IP or CIDR subnet"
        :loading="submitting"
        @click="submitApproval"
      >
        {{ submitting ? 'Approving...' : 'Approve SSH Access' }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { apiJson } from '../../../utils/api'
import { isViewerUser } from '../../../utils/formatters'
import { useToast } from '../../../utils/useToast'
import NocSelect from '../../common/NocSelect.vue'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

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
