<template>
  <NocModal
    :open="isOpen"
    title="Storage Analyzer"
    :subtitle="`Mount: ${partition?.mount_point || mountPath}`"
    size="xl"
    z-index-class="z-[20000]"
    minimizable
    :minimized="isMinimized"
    @minimize="minimize"
    @close="$emit('close')"
  >
    <template #header-extra>
      <NocButton variant="secondary" :loading="loading" @click="loadTriage">
        {{ loading ? 'Scanning...' : 'Refresh' }}
      </NocButton>
    </template>

    <template #subheader>
      <div class="px-4 py-2 border-b border-noc-border bg-noc-surface flex items-center gap-2 shrink-0 flex-wrap">
        <button
          v-for="tab in TABS"
          :key="tab.id"
          type="button"
          @click="activeTab = tab.id"
          :class="[
            'px-3 py-1.5 rounded border font-bold cursor-pointer transition text-xs',
            activeTab === tab.id ? 'bg-noc-accent/15 text-noc-accent border-noc-accent/60' : 'bg-noc-void text-noc-muted border-noc-border hover:text-noc-text'
          ]"
        >
          {{ tab.label }}
        </button>
      </div>
    </template>

    <div class="space-y-3 text-xs">
      <div v-if="errorMsg" class="p-3 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)]">{{ errorMsg }}</div>
      <div v-else-if="loading" class="py-12 text-center text-noc-muted">Scanning disk usage...</div>

      <template v-else>
        <div v-if="partition && partition.total_bytes > 0" class="p-3 rounded-lg bg-noc-surface border border-noc-border space-y-2">
          <div class="flex flex-wrap items-center justify-between gap-2 text-[11px]">
            <div class="text-noc-text font-bold">
              {{ partition.used_human }} used of {{ partition.total_human }} ({{ partition.used_percent }}%)
            </div>
            <div class="flex items-center gap-3">
              <span class="text-[var(--status-ok-text)] font-semibold">{{ partition.free_human }} free</span>
              <span v-if="totalReclaimHuman && totalReclaimHuman !== '0 B'" class="text-noc-accent font-semibold">
                {{ totalReclaimHuman }} reclaimable
              </span>
            </div>
          </div>
          <div class="w-full h-1.5 rounded bg-noc-void overflow-hidden">
            <div
              class="h-full transition-all"
              :class="partition.used_percent >= 85 ? 'bg-rose-500' : partition.used_percent >= 70 ? 'bg-amber-400' : 'bg-cyan-400'"
              :style="{ width: `${Math.min(partition.used_percent || 0, 100)}%` }"
            ></div>
          </div>
        </div>

        <div v-if="activeTab === 'hogs'" class="space-y-4">
          <div class="space-y-1.5">
            <div class="text-[11px] font-bold uppercase tracking-wider text-noc-muted">Top Directories</div>
            <div v-if="spaceHogs.length === 0" class="py-4 text-center text-noc-muted border border-dashed border-noc-border rounded">No directory usage data available.</div>
            <div v-for="(item, idx) in spaceHogs" :key="'dir-' + idx" class="p-2.5 rounded bg-noc-surface border border-noc-border flex items-center justify-between gap-3">
              <span class="text-noc-text font-mono truncate">{{ item.path }}</span>
              <span class="text-[var(--status-warn-text)] font-bold shrink-0">{{ item.human_size || item.size_human || item.size }}</span>
            </div>
          </div>

          <div class="space-y-1.5">
            <div class="text-[11px] font-bold uppercase tracking-wider text-noc-muted">Largest Files (&ge; 10 MB)</div>
            <div v-if="largestFiles.length === 0" class="py-4 text-center text-noc-muted border border-dashed border-noc-border rounded">No files &ge; 10 MB found on this mount.</div>
            <div v-for="(item, idx) in largestFiles" :key="'lf-' + idx" class="p-2.5 rounded bg-noc-surface border border-noc-border flex items-center justify-between gap-3">
              <span class="text-noc-text font-mono truncate" :title="item.path">{{ item.path }}</span>
              <div class="flex items-center gap-2 shrink-0">
                <span class="text-[var(--status-warn-text)] font-bold">{{ item.human_size || item.size_human || item.size }}</span>
                <NocButton
                  v-if="String(item.path || '').startsWith('/var/log/')"
                  variant="danger"
                  @click="truncateLog(item.path)"
                >
                  Truncate
                </NocButton>
              </div>
            </div>
          </div>

          <div v-if="runawayFiles.length > 0" class="space-y-1.5">
            <div class="text-[11px] font-bold uppercase tracking-wider text-[var(--status-warn-text)]">Fast-Growing Logs (Modified &lt; 60m, &ge; 15 MB)</div>
            <div v-for="(item, idx) in runawayFiles" :key="'rf-' + idx" class="p-2.5 rounded bg-noc-surface border border-[var(--status-warn-border)] flex items-center justify-between gap-3">
              <span class="text-noc-text font-mono truncate">{{ item.path }}</span>
              <div class="flex items-center gap-2 shrink-0">
                <span class="text-[var(--status-warn-text)] font-bold">{{ item.human_size || item.size_human || item.size }}</span>
                <NocButton
                  v-if="String(item.path || '').startsWith('/var/log/')"
                  variant="danger"
                  @click="truncateLog(item.path)"
                >
                  Truncate
                </NocButton>
              </div>
            </div>
          </div>
        </div>

        <div v-else-if="activeTab === 'ghosts'" class="space-y-1.5">
          <div v-if="ghosts.length === 0" class="py-8 text-center text-noc-muted">No deleted open file handles (&ge; 512 KB) detected.</div>
          <div v-for="(g, idx) in ghosts" :key="idx" class="p-2.5 rounded bg-noc-surface border border-noc-border flex items-center justify-between gap-3">
            <div class="min-w-0">
              <div class="text-noc-text font-mono truncate">{{ g.path || g.name }}</div>
              <div class="text-[11px] text-noc-muted">PID {{ g.pid }} ({{ g.command || g.proc }})</div>
            </div>
            <span class="text-[var(--status-warn-text)] font-bold shrink-0">{{ g.human_size || g.size_human || g.size }}</span>
          </div>
        </div>

        <div v-else class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div v-if="reclaimables.length === 0" class="sm:col-span-3 py-8 text-center text-noc-muted">No reclaimable journal, APT cache, or rotated logs detected.</div>
          <div v-for="rc in reclaimables" :key="rc.key" class="p-4 rounded-lg bg-noc-surface border border-noc-border flex flex-col justify-between gap-3">
            <div>
              <div class="flex items-center justify-between gap-2">
                <div class="font-bold text-noc-text">{{ rc.name }}</div>
                <span class="text-[var(--status-warn-text)] font-bold shrink-0">{{ rc.human_size }}</span>
              </div>
              <div class="text-[11px] text-noc-muted mt-1">{{ rc.description }}</div>
              <div v-if="rc.command" class="text-[10px] font-mono text-noc-muted mt-2 truncate" :title="rc.command">{{ rc.command }}</div>
            </div>
            <NocButton variant="primary" :loading="reclaiming === rc.key" @click="reclaimTarget(rc.key)">
              {{ reclaiming === rc.key ? 'Reclaiming...' : 'Reclaim Space' }}
            </NocButton>
          </div>
        </div>
      </template>
    </div>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../utils/api'
import { ref, watch } from 'vue'
import { useModalMinimize } from '../../utils/useModalMinimize'
import { useToast } from '../../utils/useToast'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'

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
</script>
