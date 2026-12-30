<template>
  <div class="space-y-4 font-mono">
    <!-- Posture Summary Header -->
    <div class="noc-panel rounded-xl p-4 space-y-3">
      <div class="flex items-center justify-between flex-wrap gap-3 pb-3 border-b border-noc-border">
        <div>
          <div class="flex items-center gap-3">
            <h3 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">Security Scan</h3>
            <span class="text-[11px] text-noc-sub">
              <template v-if="checks.length > 0">
                Posture Score: <strong :class="scoreClass">{{ effectiveScore }}%</strong>
                ({{ effectivePassed }} Passed · {{ effectiveFailed }} Failed<template v-if="whitelistedCount > 0"> · {{ whitelistedCount }} Whitelisted</template>)
              </template>
              <template v-else>Awaiting initial agent scan</template>
            </span>
          </div>
          <p class="text-[11px] text-noc-muted mt-0.5">
            Host intrusion, privilege escalation, and hardening posture assessment
            <span v-if="posture.scanned_at"> · Last scan: {{ formatTime(posture.scanned_at) }}</span>
          </p>
        </div>

        <div class="flex items-center gap-2">
          <div class="hidden sm:flex items-center gap-3 text-[11px] text-noc-sub mr-2">
            <span class="inline-flex items-center gap-1.5"><span class="w-2 h-2 rounded-full bg-rose-500"></span>High: {{ counts.high }}</span>
            <span class="inline-flex items-center gap-1.5"><span class="w-2 h-2 rounded-full bg-orange-400"></span>Average: {{ counts.average }}</span>
            <span class="inline-flex items-center gap-1.5"><span class="w-2 h-2 rounded-full bg-amber-400"></span>Warning: {{ counts.warning }}</span>
          </div>

          <button
            v-if="!isViewer"
            type="button"
            :disabled="!isOnline || scanning"
            @click="triggerScan"
            class="px-2.5 py-1 rounded bg-cyan-950 text-cyan-300 border border-cyan-700/60 hover:bg-cyan-900 text-xs font-bold transition inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed"
            :title="!isOnline ? 'Host offline: scan unavailable' : (scanning ? 'Security scan in progress' : 'Run immediate host posture scan')"
          >
            <svg class="w-3.5 h-3.5" :class="{ 'animate-spin': scanning }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
            <span>{{ scanning ? 'Scanning...' : 'Run Scan' }}</span>
          </button>

          <button
            type="button"
            @click="$emit('refresh')"
            class="w-[28px] h-[28px] rounded border border-noc-border bg-noc-void text-noc-sub hover:text-noc-text inline-flex items-center justify-center cursor-pointer"
            title="Refresh posture results"
            aria-label="Refresh posture results"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 21h5v-5"/></svg>
          </button>
        </div>
      </div>

      <!-- Sub-Tabs Bar: Host Posture | Web & Exposure | Webshell Scan -->
      <div class="flex items-center gap-1.5 border-b border-noc-border pb-2.5 flex-wrap">
        <button
          type="button"
          @click="activePanel = 'posture'"
          class="px-3 py-1 rounded-md text-xs font-semibold border transition cursor-pointer inline-flex items-center gap-1.5"
          :class="activePanel === 'posture' ? 'noc-accent-active' : 'bg-noc-void text-noc-sub border-noc-border hover:text-noc-text'"
        >
          <span>Host Posture</span>
          <span v-if="effectiveFailed > 0" class="text-[10px] text-rose-400">({{ effectiveFailed }})</span>
        </button>
        <button
          type="button"
          @click="activePanel = 'exposure'"
          class="px-3 py-1 rounded-md text-xs font-semibold border transition cursor-pointer inline-flex items-center gap-1.5"
          :class="activePanel === 'exposure' ? 'noc-accent-active' : 'bg-noc-void text-noc-sub border-noc-border hover:text-noc-text'"
        >
          <span>Web &amp; Exposure</span>
          <span v-if="exposureCount > 0" class="text-[10px] text-amber-400">({{ exposureCount }})</span>
        </button>
        <button
          type="button"
          @click="activePanel = 'webshell'"
          class="px-3 py-1 rounded-md text-xs font-semibold border transition cursor-pointer inline-flex items-center gap-1.5"
          :class="activePanel === 'webshell' ? 'noc-accent-active' : 'bg-noc-void text-noc-sub border-noc-border hover:text-noc-text'"
        >
          <span>Webshell Scan</span>
          <span v-if="webshellCount > 0" class="text-[10px] text-rose-400">({{ webshellCount }})</span>
        </button>
      </div>

      <!-- Panel 1: Host Posture -->
      <template v-if="activePanel === 'posture'">
      <!-- Category Breakdown Strip (Wazuh SCA style) -->
      <div v-if="categoryStats.length > 0" class="flex items-center gap-1.5 flex-wrap">
        <button
          type="button"
          @click="categoryFilter = 'all'; currentPage = 1"
          class="px-2.5 py-1 rounded text-[11px] font-semibold border transition cursor-pointer"
          :class="categoryFilter === 'all' ? 'noc-accent-active' : 'bg-noc-void text-noc-muted border-noc-border hover:text-noc-text'"
        >
          All Checks ({{ checks.length }})
        </button>
        <button
          v-for="cat in categoryStats"
          :key="cat.name"
          type="button"
          @click="categoryFilter = cat.name; currentPage = 1"
          class="px-2.5 py-1 rounded text-[11px] font-semibold border transition cursor-pointer inline-flex items-center gap-1.5"
          :class="categoryFilter === cat.name ? 'noc-accent-active' : 'bg-noc-void text-noc-sub border-noc-border hover:text-noc-text'"
        >
          <span class="w-1.5 h-1.5 rounded-full" :class="cat.failed > 0 ? 'bg-rose-500' : 'bg-emerald-500'"></span>
          <span>{{ cat.name }}</span>
          <span :class="cat.failed > 0 ? 'text-rose-400' : 'text-emerald-400'">
            ({{ cat.passed }}/{{ cat.total }}{{ cat.failed > 0 ? ` · ${cat.failed} Failed` : ' Passed' }})
          </span>
        </button>
      </div>

      <!-- Filter Bar -->
      <div class="flex items-center justify-between flex-wrap gap-2">
        <div class="flex items-center gap-1.5">
          <button
            v-for="f in ['all', 'failed', 'passed']"
            :key="f"
            type="button"
            @click="statusFilter = f; currentPage = 1"
            class="px-2.5 py-1 rounded text-[11px] font-semibold uppercase tracking-wide border transition cursor-pointer"
            :class="statusFilter === f ? 'noc-accent-active' : 'bg-noc-void text-noc-muted border-noc-border hover:text-noc-text'"
          >
            {{ f }}
          </button>
        </div>
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Search checks, paths, evidence..."
          class="bg-noc-void border border-noc-border focus:border-cyan-500 rounded px-3 py-1 text-xs text-noc-text outline-none w-full sm:w-64"
        />
      </div>

      <!-- Host Posture Checks Table -->
      <div class="overflow-x-auto border border-noc-border rounded-lg">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="bg-noc-void border-b border-noc-border text-[10px] uppercase text-noc-muted">
              <th class="py-2 px-3">Status</th>
              <th class="py-2 px-3">Severity</th>
              <th class="py-2 px-3">Check</th>
              <th class="py-2 px-3">Category</th>
              <th class="py-2 px-3">Evidence</th>
              <th class="py-2 px-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-noc-border/60">
            <tr v-if="pagedChecks.length === 0">
              <td colspan="6" class="py-8 text-center text-noc-muted">
                No host posture checks match the current filter.
              </td>
            </tr>
            <tr v-for="chk in pagedChecks" :key="chk.id" class="hover:bg-noc-card-hover/60">
              <td class="py-2 px-3 whitespace-nowrap">
                <span v-if="chk.status === 'skipped'" class="text-[11px] font-bold text-noc-muted">SKIPPED</span>
                <span v-else-if="isIgnored(chk.id)" class="text-[11px] font-bold text-noc-muted">WHITELISTED</span>
                <span v-else-if="chk.status === 'failed'" class="text-[11px] font-bold text-rose-400">FAILED</span>
                <span v-else class="text-[11px] font-bold text-emerald-400">PASSED</span>
              </td>
              <td class="py-2 px-3 whitespace-nowrap">
                <span class="inline-flex items-center gap-1.5 text-[11px] capitalize" :class="sevTextClass(chk.severity, chk.status)">
                  <span class="w-2 h-2 rounded-full" :class="sevDotClass(chk.severity, chk.status)"></span>
                  {{ (chk.status === 'passed' || chk.status === 'skipped') ? 'info' : chk.severity }}
                </span>
              </td>
              <td class="py-2 px-3 font-semibold text-noc-text">{{ chk.title }}</td>
              <td class="py-2 px-3 text-noc-sub whitespace-nowrap">{{ chk.category }}</td>
              <td class="py-2 px-3 text-noc-sub max-w-md truncate" :title="chk.evidence">{{ chk.evidence }}</td>
              <td class="py-2 px-3 text-right whitespace-nowrap">
                <div class="inline-flex items-center gap-1">
                  <button
                    type="button"
                    @click="selectedCheck = chk"
                    class="w-[26px] h-[26px] rounded border border-noc-border bg-noc-void text-noc-sub hover:text-cyan-300 hover:border-cyan-600/60 inline-flex items-center justify-center cursor-pointer"
                    title="View check details & remediation"
                    aria-label="View check details"
                  >
                    <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>
                  </button>
                  <button
                    v-if="!isViewer && chk.status === 'failed'"
                    type="button"
                    :disabled="busyIgnore"
                    @click="toggleIgnore(chk.id, !isIgnored(chk.id))"
                    class="w-[26px] h-[26px] rounded border border-noc-border bg-noc-void inline-flex items-center justify-center cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed"
                    :class="isIgnored(chk.id) ? 'text-amber-300 border-amber-600/60' : 'text-noc-sub hover:text-amber-300'"
                    :title="isIgnored(chk.id) ? 'Remove from whitelist' : 'Whitelist this finding'"
                    :aria-label="isIgnored(chk.id) ? 'Remove from whitelist' : 'Whitelist this finding'"
                  >
                    <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <NocTablePagination
        :total="filteredChecks.length"
        :page="currentPage"
        :page-size="pageSize"
        unit-label="checks"
        @update:page="currentPage = $event"
        @update:page-size="pageSize = $event; currentPage = 1"
      />
      </template>

      <!-- Panel 2: Web & Exposure -->
      <WorkspaceSecurityExposurePanel
        v-else-if="activePanel === 'exposure'"
        :web-exposure="securityScanData?.web_exposure"
        :is-online="isOnline"
        :is-viewer="isViewer"
        @open-file-manager="path => $emit('open-file-manager', path)"
      />

      <!-- Panel 3: Webshell Scan -->
      <WorkspaceSecurityWebshellPanel
        v-else-if="activePanel === 'webshell'"
        :server-id="serverId"
        :webshell-scan="securityScanData?.webshell_scan"
        :quarantined-files="securityScanData?.quarantined_files"
        :ignored-hashes="securityScanData?.ignored_webshell_hashes"
        :is-online="isOnline"
        :is-viewer="isViewer"
        @refresh="$emit('refresh')"
        @open-file-manager="path => $emit('open-file-manager', path)"
      />
    </div>

    <!-- Detail Modal (No backdrop close; Close button or Esc only) -->
    <div v-if="selectedCheck" class="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
      <div class="bg-noc-surface border border-noc-border rounded-xl max-w-xl w-full p-4 space-y-3 shadow-xl">
        <div class="flex items-center justify-between border-b border-noc-border pb-2">
          <h4 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">{{ selectedCheck.title }}</h4>
          <button type="button" @click="selectedCheck = null" class="w-[26px] h-[26px] rounded border border-noc-border bg-noc-void text-noc-sub hover:text-noc-text inline-flex items-center justify-center cursor-pointer" title="Close" aria-label="Close">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <div class="space-y-2 text-xs">
          <div><span class="text-noc-muted">Category:</span> <span class="text-noc-text">{{ selectedCheck.category }}</span></div>
          <div><span class="text-noc-muted">Target:</span> <span class="text-noc-text">{{ selectedCheck.target }}</span></div>
          <div>
            <div class="text-noc-muted mb-1">Evidence:</div>
            <pre class="p-2.5 rounded bg-noc-void border border-noc-border text-[11px] text-noc-text whitespace-pre-wrap break-all">{{ selectedCheck.evidence }}</pre>
          </div>
          <div>
            <div class="text-noc-muted mb-1">Recommended Remediation:</div>
            <pre class="p-2.5 rounded bg-noc-void border border-noc-border text-[11px] text-emerald-300 whitespace-pre-wrap break-all">{{ selectedCheck.remediation }}</pre>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { apiFetch } from '../../../utils/api'
import { useToast } from '../../../utils/useToast'
import NocTablePagination from '../../common/NocTablePagination.vue'
import WorkspaceSecurityExposurePanel from './WorkspaceSecurityExposurePanel.vue'
import WorkspaceSecurityWebshellPanel from './WorkspaceSecurityWebshellPanel.vue'

const props = defineProps({
  serverId: { type: Number, required: true },
  securityScanData: { type: Object, default: () => ({ host_posture: {}, ignored_checks: [] }) },
  isOnline: { type: Boolean, default: false },
  isViewer: { type: Boolean, default: false },
})

const emit = defineEmits(['refresh', 'scan-triggered', 'open-file-manager'])
const toast = useToast()
const activePanel = ref('posture')
const statusFilter = ref('all')
const categoryFilter = ref('all')
const searchQuery = ref('')
const currentPage = ref(1)
const pageSize = ref(10)
const scanning = ref(false)
const busyIgnore = ref(false)
const selectedCheck = ref(null)

const posture = computed(() => props.securityScanData?.host_posture || {})
const ignoredSet = computed(() => new Set(props.securityScanData?.ignored_checks || []))
const isIgnored = (id) => ignoredSet.value.has(id)

const checks = computed(() => Array.isArray(posture.value?.checks) ? posture.value.checks : [])
const exposureCount = computed(() => (props.securityScanData?.web_exposure?.port_exposures?.length || 0) + (props.securityScanData?.web_exposure?.sensitive_files?.length || 0))
const webshellCount = computed(() => {
  const ign = new Set(props.securityScanData?.ignored_webshell_hashes || [])
  return (props.securityScanData?.webshell_scan?.findings || []).filter(f => !ign.has(f.sha256)).length
})

const evaluableChecks = computed(() => checks.value.filter(i => i.status !== 'skipped'))
const whitelistedCount = computed(() => evaluableChecks.value.filter(i => i.status === 'failed' && isIgnored(i.id)).length)
const effectiveFailed = computed(() => evaluableChecks.value.filter(i => i.status === 'failed' && !isIgnored(i.id)).length)
const effectivePassed = computed(() => evaluableChecks.value.filter(i => i.status === 'passed' || isIgnored(i.id)).length)
const effectiveScore = computed(() => {
  const total = evaluableChecks.value.length
  if (!total) return 100
  return Math.round((effectivePassed.value * 100) / total)
})

const counts = computed(() => {
  const c = { high: 0, average: 0, warning: 0 }
  for (const item of checks.value) {
    if (item.status === 'failed' && !isIgnored(item.id)) {
      if (item.severity === 'high') c.high++
      else if (item.severity === 'average') c.average++
      else if (item.severity === 'warning') c.warning++
    }
  }
  return c
})

const scoreClass = computed(() => {
  const s = effectiveScore.value
  if (s >= 90) return 'text-emerald-400'
  if (s >= 70) return 'text-amber-400'
  return 'text-rose-400'
})

const categoryStats = computed(() => {
  const map = new Map()
  for (const item of evaluableChecks.value) {
    const name = item.category || 'General'
    if (!map.has(name)) map.set(name, { name, passed: 0, failed: 0, total: 0 })
    const entry = map.get(name)
    entry.total++
    if (item.status === 'passed' || isIgnored(item.id)) entry.passed++
    else entry.failed++
  }
  return Array.from(map.values())
})

const filteredChecks = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return checks.value.filter((item) => {
    if (categoryFilter.value !== 'all' && item.category !== categoryFilter.value) return false
    if (statusFilter.value !== 'all' && item.status !== statusFilter.value) return false
    if (!q) return true
    return (
      (item.title || '').toLowerCase().includes(q) ||
      (item.category || '').toLowerCase().includes(q) ||
      (item.target || '').toLowerCase().includes(q) ||
      (item.evidence || '').toLowerCase().includes(q)
    )
  })
})

const pagedChecks = computed(() => {
  if (pageSize.value === 'all') return filteredChecks.value
  const lim = Number(pageSize.value) || 10
  const start = (currentPage.value - 1) * lim
  return filteredChecks.value.slice(start, start + lim)
})

function sevTextClass(sev, st) {
  if (st === 'skipped') return 'text-noc-muted'
  if (st === 'passed') return 'text-emerald-400'
  if (sev === 'high') return 'text-rose-400'
  if (sev === 'average') return 'text-orange-400'
  return 'text-amber-400'
}

function sevDotClass(sev, st) {
  if (st === 'skipped') return 'bg-noc-muted'
  if (st === 'passed') return 'bg-emerald-500'
  if (sev === 'high') return 'bg-rose-500'
  if (sev === 'average') return 'bg-orange-400'
  return 'bg-amber-400'
}

function formatTime(iso) {
  if (!iso) return '-'
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString()
}

async function triggerScan() {
  if (!props.isOnline || scanning.value) return
  scanning.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/actions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'security_scan', params: {} }),
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({}))
      toast.error(err.detail || 'Failed to dispatch security scan.')
      return
    }
    toast.success('Host posture scan dispatched. Results will update shortly.')
    setTimeout(() => emit('refresh'), 2500)
  } finally {
    scanning.value = false
  }
}

async function toggleIgnore(checkId, ignore) {
  busyIgnore.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/security-scan/ignore`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ check_id: checkId, ignore }),
    })
    if (!res.ok) {
      toast.error('Failed to update posture whitelist.')
      return
    }
    emit('refresh')
  } finally {
    busyIgnore.value = false
  }
}

function onKeyDown(e) {
  if (e.key === 'Escape' && selectedCheck.value) {
    selectedCheck.value = null
  }
}

onMounted(() => window.addEventListener('keydown', onKeyDown))
onUnmounted(() => window.removeEventListener('keydown', onKeyDown))
</script>
