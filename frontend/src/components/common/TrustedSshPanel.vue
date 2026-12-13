<template>
  <div class="noc-panel rounded-xl p-4 space-y-3 font-mono">
    <div class="flex items-center justify-between flex-wrap gap-2 pb-2 border-b border-cyan-500/20">
      <div class="flex items-center gap-2">
        <svg class="w-4 h-4 text-emerald-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
          <path d="m9 12 2 2 4-4"/>
        </svg>
        <h3 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">
          {{ serverId ? 'Trusted SSH Sources' : 'Global Trusted SSH Sources' }}
        </h3>
        <span class="px-1.5 py-0.5 rounded text-[10px] font-bold bg-emerald-950/70 text-emerald-300 border border-emerald-700/60">
          {{ rules.length }}
        </span>
      </div>

      <button
        v-if="!isViewer"
        type="button"
        @click="showAddForm = !showAddForm"
        class="px-2.5 py-1 rounded text-[11px] font-bold bg-emerald-950/80 hover:bg-emerald-900 text-emerald-300 border border-emerald-600/50 transition cursor-pointer"
        title="Add a trusted SSH user and IP/CIDR rule"
      >
        {{ showAddForm ? 'Cancel' : '+ Add Trusted Source' }}
      </button>
    </div>

    <!-- Inline Add Form -->
    <form v-if="showAddForm && !isViewer" @submit.prevent="submitNewRule" class="p-3 rounded-lg bg-noc-void border border-emerald-800/40 grid grid-cols-1 md:grid-cols-5 gap-2 text-xs">
      <input
        v-model="form.ssh_user"
        type="text"
        required
        placeholder="SSH user (or *)"
        class="bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-200 focus:border-emerald-400 focus:outline-none"
      />
      <input
        v-model="form.source_ip"
        type="text"
        required
        placeholder="IP or CIDR (e.g. 103.10.20.0/24)"
        class="bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-200 focus:border-emerald-400 focus:outline-none"
      />
      <select
        v-model="form.scope"
        class="bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-200 focus:border-emerald-400 focus:outline-none cursor-pointer"
      >
        <option value="temporary_24h">24 Hours</option>
        <option value="temporary_168h">7 Days</option>
        <option value="permanent">Permanent</option>
      </select>
      <input
        v-model="form.reason"
        type="text"
        placeholder="Reason (e.g. Office VPN)"
        class="bg-noc-surface border border-gray-700 rounded px-2.5 py-1.5 text-gray-200 focus:border-emerald-400 focus:outline-none"
      />
      <button
        type="submit"
        :disabled="saving"
        class="px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-bold transition cursor-pointer disabled:opacity-50"
      >
        {{ saving ? 'Saving...' : 'Save Rule' }}
      </button>
    </form>

    <!-- Rules Table -->
    <div v-if="loading" class="text-xs text-gray-400 py-4 text-center">Loading trusted SSH sources...</div>
    <div v-else-if="rules.length === 0" class="text-xs text-gray-400 py-4 text-center">
      No trusted SSH sources configured{{ serverId ? ' for this host' : '' }}.
    </div>
    <div v-else class="overflow-x-auto">
      <table class="w-full text-left border-collapse text-xs">
        <thead>
          <tr class="border-b border-gray-800 text-[11px] text-gray-400 uppercase tracking-wider">
            <th class="py-2 pr-3">SSH User</th>
            <th class="py-2 pr-3">Source IP / CIDR</th>
            <th class="py-2 pr-3">Scope</th>
            <th class="py-2 pr-3">Expires</th>
            <th class="py-2 pr-3">Reason</th>
            <th class="py-2 pr-3">Approved By</th>
            <th v-if="!isViewer" class="py-2 text-right">Actions</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/60">
          <tr v-for="r in pagedRules" :key="r.id" class="hover:bg-white/[0.02]">
            <td class="py-2 pr-3 font-bold text-emerald-300">{{ r.ssh_user }}</td>
            <td class="py-2 pr-3 text-cyan-300">{{ r.source_ip }}</td>
            <td class="py-2 pr-3">
              <span
                class="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase border"
                :class="r.is_global ? 'bg-cyan-950/70 text-cyan-300 border-cyan-700/60' : 'bg-gray-900 text-gray-300 border-gray-700'"
              >
                {{ r.is_global ? 'Global' : 'Host' }} · {{ r.scope }}
              </span>
            </td>
            <td class="py-2 pr-3 text-gray-400">{{ r.expires_at ? formatFullTime(r.expires_at) : 'Never' }}</td>
            <td class="py-2 pr-3 text-gray-300">{{ r.reason || '-' }}</td>
            <td class="py-2 pr-3 text-gray-400">{{ r.created_by }}</td>
            <td v-if="!isViewer" class="py-2 text-right">
              <button
                type="button"
                @click="revokeRule(r)"
                class="inline-flex items-center justify-center w-[26px] h-[26px] rounded bg-rose-950/70 hover:bg-rose-700 text-rose-300 hover:text-white border border-rose-700/60 transition cursor-pointer"
                :title="`Revoke trusted rule for ${r.ssh_user}@${r.source_ip}`"
                aria-label="Revoke"
              >
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/>
                </svg>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <NocTablePagination
        v-model:currentPage="currentPage"
        v-model:pageSize="pageSize"
        :totalItems="rules.length"
      />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { apiFetch } from '../../utils/api'
import { formatFullTime } from '../../utils/formatters'
import { useToast } from '../../utils/useToast'
import NocTablePagination from './NocTablePagination.vue'

const toast = useToast()

const props = defineProps({
  serverId: { type: Number, default: null },
  isViewer: { type: Boolean, default: false },
  refreshKey: { type: Number, default: 0 },
})

const emit = defineEmits(['changed'])

const rules = ref([])
const loading = ref(false)
const saving = ref(false)
const showAddForm = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)

const form = ref({
  ssh_user: '',
  source_ip: '',
  scope: 'temporary_24h',
  reason: '',
})

const pagedRules = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return rules.value.slice(start, start + pageSize.value)
})

async function fetchRules() {
  loading.value = true
  try {
    const qs = props.serverId ? `?server_id=${props.serverId}` : ''
    const res = await apiFetch(`/api/trusted-ssh${qs}`)
    if (res.ok) {
      rules.value = res.rules || []
    }
  } catch {
    rules.value = []
  } finally {
    loading.value = false
  }
}

async function submitNewRule() {
  saving.value = true
  try {
    const isPerm = form.value.scope === 'permanent'
    const hours = form.value.scope === 'temporary_168h' ? 168 : 24
    const res = await apiFetch('/api/trusted-ssh', {
      method: 'POST',
      body: {
        server_id: props.serverId || null,
        ssh_user: form.value.ssh_user.trim(),
        source_ip: form.value.source_ip.trim(),
        scope: isPerm ? 'permanent' : 'temporary',
        duration_hours: isPerm ? null : hours,
        reason: form.value.reason.trim(),
      },
    })
    if (res.ok) {
      toast.success(res.message || 'Trusted SSH rule added.')
      form.value = { ssh_user: '', source_ip: '', scope: 'temporary_24h', reason: '' }
      showAddForm.value = false
      await fetchRules()
      emit('changed')
    } else {
      toast.error(res.detail || 'Failed to add trusted SSH rule.')
    }
  } catch (err) {
    toast.error(err.message || 'Failed to add trusted SSH rule.')
  } finally {
    saving.value = false
  }
}

async function revokeRule(rule) {
  try {
    const res = await apiFetch(`/api/trusted-ssh/${rule.id}`, { method: 'DELETE' })
    if (res.ok) {
      toast.success(res.message || 'Trusted SSH rule revoked.')
      await fetchRules()
      emit('changed')
    } else {
      toast.error(res.detail || 'Failed to revoke rule.')
    }
  } catch (err) {
    toast.error(err.message || 'Failed to revoke rule.')
  }
}

watch(() => [props.serverId, props.refreshKey], () => {
  currentPage.value = 1
  fetchRules()
})

onMounted(fetchRules)
</script>
