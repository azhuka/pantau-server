<template>
  <div class="space-y-4">
    <!-- KPI Strip -->
    <div class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-2.5 font-mono">
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-cyan-400">
        <div class="text-[11px] text-noc-muted uppercase font-bold">Total Endpoints</div>
        <div class="text-xl font-black text-noc-text mt-0.5">{{ summary.total || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-emerald-400">
        <div class="text-[11px] text-noc-muted uppercase font-bold">Up</div>
        <div class="text-xl font-black text-emerald-400 mt-0.5">{{ summary.up || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-rose-500">
        <div class="text-[11px] text-noc-muted uppercase font-bold">Down</div>
        <div class="text-xl font-black text-rose-400 mt-0.5">{{ summary.down || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-amber-400">
        <div class="text-[11px] text-noc-muted uppercase font-bold">Degraded</div>
        <div class="text-xl font-black text-amber-400 mt-0.5">{{ summary.degraded || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-purple-400">
        <div class="text-[11px] text-noc-muted uppercase font-bold">Avg Latency</div>
        <div class="text-xl font-black text-noc-text mt-0.5">{{ summary.avg_latency_ms !== null && summary.avg_latency_ms !== undefined ? `${summary.avg_latency_ms} ms` : '-' }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-sky-400">
        <div class="text-[11px] text-noc-muted uppercase font-bold">24h Uptime</div>
        <div class="text-xl font-black text-sky-300 mt-0.5">{{ summary.avg_uptime_24h !== null && summary.avg_uptime_24h !== undefined ? `${summary.avg_uptime_24h}%` : '-' }}</div>
      </div>
    </div>

    <!-- Split-Pane Master-Detail (Uptime Kuma Style) -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start mb-8">
      <!-- Left Pane: Search, Filter & Monitor List -->
      <div class="lg:col-span-5 noc-panel rounded-xl p-3 space-y-3">
        <div class="flex items-center justify-between border-b border-noc-border pb-2">
          <h3 class="text-xs font-bold uppercase tracking-wider text-noc-text flex items-center gap-2">
            <svg class="w-3.5 h-3.5 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>
            </svg>
            <span>Endpoint Assets</span>
          </h3>
          <span class="text-[11px] font-mono text-noc-muted">{{ probes.length }} of {{ summary.total || 0 }} endpoints</span>
        </div>
        <div class="space-y-2 text-xs font-mono">
          <div class="flex items-center gap-2">
            <input
              v-model="searchQuery"
              type="search"
              placeholder="Search endpoint, URL, IP..."
              class="bg-noc-void border border-noc-border focus:border-cyan-500 rounded-md px-2.5 py-1.5 text-noc-text flex-1 min-w-0 outline-none"
            />
            <button
              type="button"
              @click="fetchProbes"
              class="p-1.5 rounded-md bg-noc-void border border-noc-border hover:border-cyan-500 text-noc-sub hover:text-cyan-300 cursor-pointer shrink-0"
              title="Refresh Endpoints"
              aria-label="Refresh Endpoints"
            >
              <svg class="w-4 h-4" :class="loading ? 'animate-spin' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
            </button>
          </div>
          <div class="flex flex-wrap items-center gap-1.5">
            <NocSelect
              v-model="typeFilter"
              class="flex-1 min-w-[110px]"
              full-width
              aria-label="Protocol Filter"
              :options="[
                { value: 'all', label: 'All Protocols' },
                { value: 'web', label: 'HTTP / HTTPS' },
                { value: 'icmp', label: 'ICMP Ping' },
                { value: 'tcp', label: 'TCP Port' },
              ]"
            />
            <NocSelect
              v-model="statusFilter"
              class="flex-1 min-w-[100px]"
              full-width
              aria-label="Status Filter"
              :options="[
                { value: 'all', label: 'All Statuses' },
                { value: 'up', label: 'UP' },
                { value: 'down', label: 'DOWN' },
                { value: 'degraded', label: 'Degraded' },
                { value: 'paused', label: 'Paused' },
              ]"
            />
            <NocSelect
              v-model="serverFilter"
              class="flex-1 min-w-[110px]"
              full-width
              aria-label="Host Filter"
              :options="serverFilterOptions"
            />
            <button
              v-if="searchQuery || typeFilter !== 'all' || statusFilter !== 'all' || serverFilter !== 'all'"
              type="button"
              @click="resetFilters"
              class="px-2 py-1 rounded bg-noc-elevated hover:bg-noc-card text-amber-300 font-bold cursor-pointer"
            >Reset</button>
          </div>
        </div>

        <!-- Monitor List -->
        <div class="space-y-1.5 max-h-[600px] overflow-y-auto custom-scrollbar pr-0.5">
          <button
            v-for="p in probes"
            :key="p.id"
            type="button"
            @click="selectProbe(p)"
            class="w-full text-left p-2.5 rounded-lg border transition cursor-pointer block"
            :class="selectedProbe?.id === p.id ? 'bg-cyan-950/35 border-cyan-500/70' : 'bg-noc-void/60 border-noc-border hover:border-noc-border-strong hover:bg-noc-surface/60'"
          >
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-2 min-w-0">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold uppercase shrink-0" :class="statusBadgeClass(p.status)">
                  {{ p.uptime_24h ?? 100 }}%
                </span>
                <span class="font-semibold text-xs text-noc-text truncate">{{ p.name }}</span>
              </div>
              <div class="flex items-center gap-1.5 shrink-0 font-mono text-[10px]">
                <span class="px-1.5 py-0.5 rounded bg-noc-elevated text-cyan-300 border border-noc-border uppercase font-bold">{{ p.probe_type }}</span>
                <span class="text-noc-muted w-12 text-right">{{ p.last_latency_ms !== null ? `${Math.round(p.last_latency_ms)}ms` : '-' }}</span>
              </div>
            </div>

            <div class="flex items-center justify-between gap-2 mt-1.5">
              <span class="text-[11px] font-mono text-noc-muted truncate">{{ p.target }}{{ p.port ? `:${p.port}` : '' }}</span>
              <span class="text-[10px] font-mono text-noc-muted shrink-0">{{ p.server_hostname || 'Standalone' }}</span>
            </div>

            <!-- Compact 24-bar Heartbeat Strip -->
            <div class="flex items-center gap-0.5 h-2.5 mt-2">
              <div
                v-for="(chk, idx) in padChecks(p.recent_checks)"
                :key="idx"
                class="flex-1 h-full rounded-[2px]"
                :class="chk ? (chk.status === 'up' ? 'bg-emerald-400' : (chk.status === 'degraded' ? 'bg-amber-400' : 'bg-rose-500')) : 'bg-noc-elevated/60'"
                :title="chk ? `${String(chk.status).toUpperCase()} · ${chk.latency_ms !== null ? Math.round(chk.latency_ms) + ' ms' : '-'}` : 'No data'"
              ></div>
            </div>
          </button>

          <div v-if="loading && probes.length === 0" class="py-12 px-4 text-center text-xs text-cyan-400 font-mono">
            Loading endpoints...
          </div>
          <div v-else-if="!loading && probes.length === 0" class="py-12 px-4 text-center text-xs text-noc-muted font-mono">
            No endpoints match your filter. Click "+ Add Endpoint" above to monitor HTTP/HTTPS, ICMP Ping, or TCP Port targets.
          </div>
        </div>
      </div>

      <!-- Right Pane: Selected Endpoint Detail & Controls -->
      <div class="lg:col-span-7">
        <EndpointDetailPane
          :probe="selectedProbe"
          :loading="loading"
          :can-manage="canManage"
          :testing-id="testingId"
          :toggling-id="togglingId"
          @test="testNow"
          @toggle="toggleProbe"
          @edit="(p) => $emit('edit-probe', p)"
          @delete="deleteProbe"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useEndpointInventory } from '../../utils/useEndpointInventory'
import EndpointDetailPane from './EndpointDetailPane.vue'
import NocSelect from '../common/NocSelect.vue'

defineProps({
  canManage: { type: Boolean, default: false },
})
const emit = defineEmits(['edit-probe', 'count-updated'])

const {
  probes, serverOptions, summary, loading, searchQuery, typeFilter, statusFilter, serverFilter,
  selectedProbe, testingId, togglingId,
  selectProbe, statusBadgeClass, fetchProbes, resetFilters, testNow, toggleProbe, deleteProbe,
} = useEndpointInventory({ emit })

const serverFilterOptions = computed(() => [
  { value: 'all', label: 'All Hosts' },
  { value: 'standalone', label: 'Standalone' },
  ...serverOptions.value.map((srv) => ({ value: String(srv.id), label: srv.hostname })),
])

function padChecks(checks) {
  const list = Array.isArray(checks) ? checks.slice(-24) : []
  const pad = Math.max(0, 24 - list.length)
  return [...Array(pad).fill(null), ...list]
}

defineExpose({ fetchProbes })
</script>
