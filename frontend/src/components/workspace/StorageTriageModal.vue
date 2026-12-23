<template>
  <div
    v-if="isOpen"
    v-show="!isMinimized"
    class="fixed inset-0 z-[20000] bg-black/85 flex items-center justify-center p-4 text-xs"
  >
    <div class="bg-noc-card border border-cyan-500/40 rounded-xl w-full max-w-4xl max-h-[85vh] flex flex-col shadow-lg overflow-hidden">
      <div class="px-5 py-3 border-b border-gray-800 bg-noc-surface flex items-center justify-between shrink-0">
        <div class="flex items-center gap-2.5">
          <h3 class="text-sm font-bold text-cyan-300">Storage Analyzer</h3>
          <span class="text-[11px] text-gray-400">Mount: {{ partition?.mount_point || mountPath }}</span>
        </div>
        <div class="flex items-center gap-2">
          <button
            type="button"
            @click="loadTriage"
            :disabled="loading"
            class="px-2.5 py-1 rounded border border-gray-700 bg-gray-900 text-gray-300 hover:text-white cursor-pointer disabled:opacity-40"
          >
            {{ loading ? 'Scanning...' : 'Refresh' }}
          </button>
          <button type="button" @click="minimize" class="p-1 text-gray-400 hover:text-cyan-300 cursor-pointer" title="Minimize" aria-label="Minimize">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
              <line x1="5" y1="12" x2="19" y2="12"/>
            </svg>
          </button>
          <button type="button" @click="$emit('close')" class="p-1 text-gray-400 hover:text-white cursor-pointer" title="Close" aria-label="Close">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
            </svg>
          </button>
        </div>
      </div>

      <div class="px-5 py-2 border-b border-gray-800 bg-noc-surface flex items-center gap-2 shrink-0">
        <button
          v-for="tab in TABS"
          :key="tab.id"
          type="button"
          @click="activeTab = tab.id"
          :class="[
            'px-3 py-1.5 rounded border font-bold cursor-pointer transition',
            activeTab === tab.id ? 'bg-cyan-950 text-cyan-300 border-cyan-500/60' : 'bg-gray-900/60 text-gray-400 border-gray-800 hover:text-white'
          ]"
        >
          {{ tab.label }}
        </button>
      </div>

      <div class="p-5 overflow-y-auto flex-1 space-y-3">
        <div v-if="errorMsg" class="p-3 rounded bg-rose-950/60 border border-rose-700/60 text-rose-200">{{ errorMsg }}</div>
        <div v-else-if="loading" class="py-12 text-center text-gray-400">Scanning disk usage...</div>

        <template v-else>
          <!-- Partition Summary -->
          <div v-if="partition && partition.total_bytes > 0" class="p-3 rounded-lg bg-gray-900/70 border border-gray-800 space-y-2">
            <div class="flex flex-wrap items-center justify-between gap-2 text-[11px]">
              <div class="text-gray-200 font-bold">
                {{ partition.used_human }} used of {{ partition.total_human }} ({{ partition.used_percent }}%)
              </div>
              <div class="flex items-center gap-3">
                <span class="text-emerald-300 font-semibold">{{ partition.free_human }} free</span>
                <span v-if="totalReclaimHuman && totalReclaimHuman !== '0 B'" class="text-cyan-300 font-semibold">
                  {{ totalReclaimHuman }} reclaimable
                </span>
              </div>
            </div>
            <div class="w-full h-1.5 rounded bg-gray-800 overflow-hidden">
              <div
                class="h-full transition-all"
                :class="partition.used_percent >= 85 ? 'bg-rose-500' : partition.used_percent >= 70 ? 'bg-amber-400' : 'bg-cyan-400'"
                :style="{ width: `${Math.min(partition.used_percent || 0, 100)}%` }"
              ></div>
            </div>
          </div>

          <div v-if="activeTab === 'hogs'" class="space-y-4">
            <div class="space-y-1.5">
              <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">Top Directories</div>
              <div v-if="spaceHogs.length === 0" class="py-4 text-center text-gray-500 border border-dashed border-gray-800 rounded">No directory usage data available.</div>
              <div v-for="(item, idx) in spaceHogs" :key="'dir-' + idx" class="p-2.5 rounded bg-gray-900/60 border border-gray-800 flex items-center justify-between gap-3">
                <span class="text-gray-200 font-mono truncate">{{ item.path }}</span>
                <span class="text-amber-300 font-bold shrink-0">{{ item.human_size || item.size_human || item.size }}</span>
              </div>
            </div>

            <div class="space-y-1.5">
              <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">Largest Files (&ge; 10 MB)</div>
              <div v-if="largestFiles.length === 0" class="py-4 text-center text-gray-500 border border-dashed border-gray-800 rounded">No files &ge; 10 MB found on this mount.</div>
              <div v-for="(item, idx) in largestFiles" :key="'lf-' + idx" class="p-2.5 rounded bg-gray-900/60 border border-gray-800 flex items-center justify-between gap-3">
                <span class="text-gray-200 font-mono truncate" :title="item.path">{{ item.path }}</span>
                <div class="flex items-center gap-2 shrink-0">
                  <span class="text-amber-300 font-bold">{{ item.human_size || item.size_human || item.size }}</span>
                  <button
                    v-if="String(item.path || '').startsWith('/var/log/')"
                    type="button"
                    @click="truncateLog(item.path)"
                    class="px-2 py-0.5 rounded bg-rose-950/80 border border-rose-700 text-rose-200 hover:bg-rose-800 cursor-pointer"
                  >
                    Truncate
                  </button>
                </div>
              </div>
            </div>

            <div v-if="runawayFiles.length > 0" class="space-y-1.5">
              <div class="text-[11px] font-bold uppercase tracking-wider text-amber-300">Fast-Growing Logs (Modified &lt; 60m, &ge; 15 MB)</div>
              <div v-for="(item, idx) in runawayFiles" :key="'rf-' + idx" class="p-2.5 rounded bg-gray-900/60 border border-amber-800/50 flex items-center justify-between gap-3">
                <span class="text-gray-200 font-mono truncate">{{ item.path }}</span>
                <div class="flex items-center gap-2 shrink-0">
                  <span class="text-amber-300 font-bold">{{ item.human_size || item.size_human || item.size }}</span>
                  <button
                    v-if="String(item.path || '').startsWith('/var/log/')"
                    type="button"
                    @click="truncateLog(item.path)"
                    class="px-2 py-0.5 rounded bg-rose-950/80 border border-rose-700 text-rose-200 hover:bg-rose-800 cursor-pointer"
                  >
                    Truncate
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div v-else-if="activeTab === 'ghosts'" class="space-y-1.5">
            <div v-if="ghosts.length === 0" class="py-8 text-center text-gray-500">No deleted open file handles (&ge; 512 KB) detected.</div>
            <div v-for="(g, idx) in ghosts" :key="idx" class="p-2.5 rounded bg-gray-900/60 border border-gray-800 flex items-center justify-between gap-3">
              <div class="min-w-0">
                <div class="text-gray-200 font-mono truncate">{{ g.path || g.name }}</div>
                <div class="text-[11px] text-gray-400">PID {{ g.pid }} ({{ g.command || g.proc }})</div>
              </div>
              <span class="text-amber-300 font-bold shrink-0">{{ g.human_size || g.size_human || g.size }}</span>
            </div>
          </div>

          <div v-else class="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div v-if="reclaimables.length === 0" class="sm:col-span-3 py-8 text-center text-gray-500">No reclaimable journal, APT cache, or rotated logs detected.</div>
            <div v-for="rc in reclaimables" :key="rc.key" class="p-4 rounded-lg bg-gray-900/60 border border-gray-800 flex flex-col justify-between gap-3">
              <div>
                <div class="flex items-center justify-between gap-2">
                  <div class="font-bold text-gray-100">{{ rc.name }}</div>
                  <span class="text-amber-300 font-bold shrink-0">{{ rc.human_size }}</span>
                </div>
                <div class="text-[11px] text-gray-400 mt-1">{{ rc.description }}</div>
                <div v-if="rc.command" class="text-[10px] font-mono text-gray-500 mt-2 truncate" :title="rc.command">{{ rc.command }}</div>
              </div>
              <button
                type="button"
                @click="reclaimTarget(rc.key)"
                :disabled="reclaiming === rc.key"
                class="px-3 py-1.5 rounded bg-cyan-900/70 hover:bg-cyan-700 text-cyan-100 border border-cyan-600/50 font-bold cursor-pointer disabled:opacity-40"
              >
                {{ reclaiming === rc.key ? 'Reclaiming...' : 'Reclaim Space' }}
              </button>
            </div>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { apiFetch } from '../../utils/api'
import { ref, watch } from 'vue'
import { useModalEsc } from '../../utils/useModalEsc'
import { useModalMinimize } from '../../utils/useModalMinimize'
import { useToast } from '../../utils/useToast'

const props = defineProps({
  isOpen: Boolean,
  serverId: Number,
  mountPath: { type: String, default: '/' },
})
const emit = defineEmits(['close', 'updated'])
const toast = useToast()

const TABS = [
  { id: 'hogs', label: 'Directories & Large Files' },
  { id: 'ghosts', label: 'Deleted Open Files' },
  { id: 'reclaim', label: 'Reclaim Space' },
]

const activeTab = ref('hogs')
const loading = ref(false)
const reclaiming = ref('')
const errorMsg = ref('')
const partition = ref(null)
const spaceHogs = ref([])
const largestFiles = ref([])
const runawayFiles = ref([])
const ghosts = ref([])
const reclaimables = ref([])
const totalReclaimHuman = ref('')

async function loadTriage() {
  if (!props.serverId) return
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/files/storage-triage?mount=${encodeURIComponent(props.mountPath || '/')}`)
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Storage analysis failed')
    partition.value = data.partition || null
    spaceHogs.value = data.space_hogs || data.hogs || []
    largestFiles.value = data.largest_files || data.large_files || []
    runawayFiles.value = data.runaway_files || []
    ghosts.value = data.ghost_files || data.ghosts || data.deleted_open || []
    reclaimables.value = data.reclaimables || []
    totalReclaimHuman.value = data.total_reclaim_human || ''
  } catch (e) {
    errorMsg.value = e.message || 'Storage analysis failed'
  } finally {
    loading.value = false
  }
}

async function truncateLog(path) {
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/files/truncate-log`, {
      method: 'POST',
      body: JSON.stringify({ path }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Truncate failed')
    toast.success(`Truncated ${path}`)
    await loadTriage()
    emit('updated')
  } catch (e) {
    toast.error(e.message)
  }
}

async function reclaimTarget(target) {
  reclaiming.value = target
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/files/storage-reclaim`, {
      method: 'POST',
      body: JSON.stringify({ target }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Reclaim failed')
    toast.success(data.message || `Reclaimed ${target}`)
    await loadTriage()
    emit('updated')
  } catch (e) {
    toast.error(e.message)
  } finally {
    reclaiming.value = ''
  }
}

watch(() => props.isOpen, (open) => {
  if (open) {
    activeTab.value = 'hogs'
    loadTriage()
  }
})
const { isMinimized, minimize } = useModalMinimize({
  id: 'storage-triage',
  isOpen: () => props.isOpen,
  title: () => 'Storage Analysis',
  subtitle: () => `Mount: ${partition.value?.mount_point || props.mountPath || '/'}`,
  onClose: () => emit('close'),
})
useModalEsc(() => props.isOpen && !isMinimized.value, () => emit('close'))
</script>
