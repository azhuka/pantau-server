<template>
  <div v-if="isOpen" class="fixed inset-0 z-[20000] bg-black/85 flex items-center justify-center p-4 text-xs">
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
          <button type="button" @click="$emit('close')" class="p-1 text-gray-400 hover:text-white cursor-pointer" title="Close">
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

          <!-- Tab 1: ncdu-style Interactive Disk Explorer -->
          <div v-if="activeTab === 'explorer'" class="space-y-2">
            <div class="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded bg-gray-900/90 border border-gray-800">
              <div class="flex items-center gap-1 overflow-x-auto whitespace-nowrap font-mono text-[11px]">
                <button
                  v-for="(node, idx) in treeStack"
                  :key="node.p"
                  type="button"
                  @click="jumpToStack(idx)"
                  class="hover:text-cyan-300 cursor-pointer transition"
                  :class="idx === treeStack.length - 1 ? 'text-cyan-300 font-bold' : 'text-gray-400'"
                >
                  <span v-if="idx > 0" class="text-gray-600 mx-1">/</span>{{ idx === 0 ? node.n : node.n }}
                </button>
              </div>
              <div class="flex items-center gap-2 shrink-0 text-[11px]">
                <span class="text-gray-400">{{ currentNode?.h || '0 B' }}</span>
                <button
                  v-if="treeStack.length > 1"
                  type="button"
                  @click="treeStack.pop()"
                  class="px-2 py-0.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700 cursor-pointer"
                >
                  .. Up
                </button>
              </div>
            </div>

            <div v-if="!currentChildren.length" class="py-6 text-center text-gray-500 border border-dashed border-gray-800 rounded">
              No items &ge; 512 KB in this directory.
            </div>
            <div v-else class="divide-y divide-gray-800/70 border border-gray-800 rounded-lg overflow-hidden bg-gray-900/50">
              <div
                v-for="item in currentChildren"
                :key="item.p || item.n"
                @click="item.d && item.c?.length ? treeStack.push(item) : null"
                class="px-3 py-2 flex items-center justify-between gap-3 transition"
                :class="item.d && item.c?.length ? 'hover:bg-cyan-950/30 cursor-pointer' : 'hover:bg-gray-900/80'"
              >
                <div class="flex items-center gap-2 min-w-0 flex-1">
                  <svg v-if="item.d" class="w-3.5 h-3.5 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/>
                  </svg>
                  <svg v-else class="w-3.5 h-3.5 text-gray-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
                  </svg>
                  <span class="font-mono truncate" :class="item.d ? 'text-gray-100 font-semibold' : 'text-gray-300'" :title="item.p || item.n">
                    {{ item.n }}{{ item.d ? '/' : '' }}
                  </span>
                </div>
                <div class="flex items-center gap-3 shrink-0">
                  <div class="hidden sm:flex items-center gap-1.5 w-28">
                    <div class="flex-1 h-1.5 rounded bg-gray-800 overflow-hidden">
                      <div class="h-full bg-cyan-500/80" :style="{ width: `${pctOfParent(item.s)}%` }"></div>
                    </div>
                    <span class="text-[10px] text-gray-400 w-9 text-right">{{ pctOfParent(item.s) }}%</span>
                  </div>
                  <span class="text-amber-300 font-bold w-20 text-right">{{ item.h }}</span>
                  <button
                    v-if="!item.d && String(item.p || '').startsWith('/var/log/')"
                    type="button"
                    @click.stop="truncateLog(item.p)"
                    class="px-2 py-0.5 rounded bg-rose-950/80 border border-rose-700 text-rose-200 hover:bg-rose-800 cursor-pointer"
                  >
                    Truncate
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- Tab 2: Largest & Deleted Open Files -->
          <div v-else-if="activeTab === 'files'" class="space-y-4">
            <div class="space-y-1.5">
              <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">Largest Files (&ge; 10 MB)</div>
              <div v-if="largestFiles.length === 0" class="py-4 text-center text-gray-500 border border-dashed border-gray-800 rounded">No files &ge; 10 MB found on this mount.</div>
              <div v-for="(item, idx) in largestFiles" :key="'lf-' + idx" class="p-2.5 rounded bg-gray-900/60 border border-gray-800 flex items-center justify-between gap-3">
                <span class="text-gray-200 font-mono truncate" :title="item.path">{{ item.path }}</span>
                <div class="flex items-center gap-2 shrink-0">
                  <span class="text-amber-300 font-bold">{{ item.human_size }}</span>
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

            <div class="space-y-1.5">
              <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">Deleted Open Files (&ge; 512 KB)</div>
              <div v-if="ghosts.length === 0" class="py-4 text-center text-gray-500 border border-dashed border-gray-800 rounded">No deleted open file handles detected.</div>
              <div v-for="(g, idx) in ghosts" :key="idx" class="p-2.5 rounded bg-gray-900/60 border border-gray-800 flex items-center justify-between gap-3">
                <div class="min-w-0">
                  <div class="text-gray-200 font-mono truncate">{{ g.path || g.name }}</div>
                  <div class="text-[11px] text-gray-400">PID {{ g.pid }} ({{ g.command || g.proc }})</div>
                </div>
                <span class="text-amber-300 font-bold shrink-0">{{ g.human_size || g.size }}</span>
              </div>
            </div>
          </div>

          <!-- Tab 3: Reclaim Space -->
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
import { computed, ref, watch } from 'vue'
import { apiFetch } from '../../utils/api'
import { useModalEsc } from '../../utils/useModalEsc'
import { useToast } from '../../utils/useToast'

const props = defineProps({ isOpen: Boolean, serverId: Number, mountPath: { type: String, default: '/' } })
const emit = defineEmits(['close', 'updated'])
const toast = useToast()

const TABS = [
  { id: 'explorer', label: 'Disk Explorer' },
  { id: 'files', label: 'Largest & Deleted Files' },
  { id: 'reclaim', label: 'Reclaim Space' },
]

const activeTab = ref('explorer')
const loading = ref(false)
const reclaiming = ref('')
const errorMsg = ref('')
const partition = ref(null)
const treeStack = ref([])
const largestFiles = ref([])
const ghosts = ref([])
const reclaimables = ref([])
const totalReclaimHuman = ref('')

const currentNode = computed(() => treeStack.value[treeStack.value.length - 1] || null)
const currentChildren = computed(() => currentNode.value?.c || [])

function pctOfParent(sizeBytes) {
  const total = currentNode.value?.s || 0
  if (!total || !sizeBytes) return 0
  return Math.min(100, Math.round((sizeBytes / total) * 1000) / 10)
}

function jumpToStack(idx) {
  treeStack.value = treeStack.value.slice(0, idx + 1)
}

async function loadTriage() {
  if (!props.serverId) return
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/files/storage-triage?mount=${encodeURIComponent(props.mountPath || '/')}`)
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Storage analysis failed')
    partition.value = data.partition || null
    treeStack.value = data.tree ? [data.tree] : []
    largestFiles.value = data.largest_files || []
    ghosts.value = data.ghost_files || []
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
    const res = await apiFetch(`/api/servers/${props.serverId}/files/truncate-log`, { method: 'POST', body: JSON.stringify({ path }) })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Truncate failed')
    toast.success(`Truncated ${path}`)
    await loadTriage()
    emit('updated')
  } catch (e) { toast.error(e.message) }
}

async function reclaimTarget(target) {
  reclaiming.value = target
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/files/storage-reclaim`, { method: 'POST', body: JSON.stringify({ target }) })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Reclaim failed')
    toast.success(data.message || `Reclaimed ${target}`)
    await loadTriage()
    emit('updated')
  } catch (e) { toast.error(e.message) } finally { reclaiming.value = '' }
}

watch(() => props.isOpen, (open) => {
  if (open) {
    activeTab.value = 'explorer'
    loadTriage()
  }
})
useModalEsc(() => props.isOpen, () => emit('close'))
</script>
