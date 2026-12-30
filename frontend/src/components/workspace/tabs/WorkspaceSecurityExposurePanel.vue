<template>
  <div class="space-y-4">
    <!-- Detected Webroots Info -->
    <div class="text-[11px] text-noc-sub flex items-center gap-2 flex-wrap">
      <span class="text-noc-muted uppercase font-bold text-[10px]">Detected Webroots:</span>
      <span v-if="webroots.length === 0" class="text-noc-muted">None discovered in /var/www or /home/*</span>
      <span v-for="w in webroots" :key="w" class="text-noc-text">{{ w }}</span>
    </div>

    <!-- Port & Database Exposure -->
    <div class="space-y-2">
      <h4 class="text-[11px] font-bold text-noc-sub uppercase tracking-wider">
        Network &amp; Database Exposure ({{ portExposures.length }})
      </h4>
      <div class="overflow-x-auto border border-noc-border rounded-lg">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="bg-noc-void border-b border-noc-border text-[10px] uppercase text-noc-muted">
              <th class="py-2 px-3">Severity</th>
              <th class="py-2 px-3">Port</th>
              <th class="py-2 px-3">Service</th>
              <th class="py-2 px-3">Bind Address</th>
              <th class="py-2 px-3">Firewall Status</th>
              <th class="py-2 px-3">Detail</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-noc-border/60">
            <tr v-if="portExposures.length === 0">
              <td colspan="6" class="py-6 text-center text-noc-muted">No sensitive database or admin ports exposed publicly.</td>
            </tr>
            <tr v-for="item in portExposures" :key="item.port" class="hover:bg-noc-card-hover/60">
              <td class="py-2 px-3 whitespace-nowrap capitalize">
                <span class="inline-flex items-center gap-1.5" :class="sevTextClass(item.severity)">
                  <span class="w-2 h-2 rounded-full" :class="sevDotClass(item.severity)"></span>
                  {{ item.severity }}
                </span>
              </td>
              <td class="py-2 px-3 font-bold text-noc-text">{{ item.port }}</td>
              <td class="py-2 px-3 text-noc-text">{{ item.service }}</td>
              <td class="py-2 px-3 text-noc-sub">{{ item.bind_address }}</td>
              <td class="py-2 px-3 text-amber-300">{{ item.firewall_status }}</td>
              <td class="py-2 px-3 text-noc-sub">{{ item.detail }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Sensitive Files in Webroots -->
    <div class="space-y-2">
      <h4 class="text-[11px] font-bold text-noc-sub uppercase tracking-wider">
        Sensitive Files Exposed in Webroots ({{ sensitiveFiles.length }})
      </h4>
      <div class="overflow-x-auto border border-noc-border rounded-lg">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="bg-noc-void border-b border-noc-border text-[10px] uppercase text-noc-muted">
              <th class="py-2 px-3">Severity</th>
              <th class="py-2 px-3">Category</th>
              <th class="py-2 px-3">File Path</th>
              <th class="py-2 px-3">Size</th>
              <th class="py-2 px-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-noc-border/60">
            <tr v-if="pagedFiles.length === 0">
              <td colspan="5" class="py-6 text-center text-noc-muted">No exposed .env, .git, .sql dumps, or PHP files in uploads detected.</td>
            </tr>
            <tr v-for="f in pagedFiles" :key="f.path" class="hover:bg-noc-card-hover/60">
              <td class="py-2 px-3 whitespace-nowrap capitalize">
                <span class="inline-flex items-center gap-1.5" :class="sevTextClass(f.severity)">
                  <span class="w-2 h-2 rounded-full" :class="sevDotClass(f.severity)"></span>
                  {{ f.severity }}
                </span>
              </td>
              <td class="py-2 px-3 text-noc-sub uppercase text-[10px]">{{ f.category }}</td>
              <td class="py-2 px-3 text-noc-text break-all">{{ f.path }}</td>
              <td class="py-2 px-3 text-noc-sub whitespace-nowrap">{{ formatBytes(f.size_bytes) }}</td>
              <td class="py-2 px-3 text-right whitespace-nowrap">
                <button
                  v-if="!isViewer"
                  type="button"
                  :disabled="!isOnline"
                  @click="$emit('open-file-manager', parentDir(f.path))"
                  class="w-[26px] h-[26px] rounded border border-noc-border bg-noc-void text-noc-sub hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed"
                  :title="isOnline ? 'Open directory in File Manager' : 'Host offline: File Manager unavailable'"
                  aria-label="Open directory in File Manager"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/></svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <NocTablePagination
        :total="sensitiveFiles.length"
        :page="currentPage"
        :page-size="pageSize"
        unit-label="files"
        @update:page="currentPage = $event"
        @update:page-size="pageSize = $event; currentPage = 1"
      />
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import NocTablePagination from '../../common/NocTablePagination.vue'

const props = defineProps({
  webExposure: { type: Object, default: () => ({ webroots: [], port_exposures: [], sensitive_files: [] }) },
  isOnline: { type: Boolean, default: false },
  isViewer: { type: Boolean, default: false },
})

defineEmits(['open-file-manager'])
const currentPage = ref(1)
const pageSize = ref(10)

const webroots = computed(() => props.webExposure?.webroots || [])
const portExposures = computed(() => props.webExposure?.port_exposures || [])
const sensitiveFiles = computed(() => props.webExposure?.sensitive_files || [])
const pagedFiles = computed(() => {
  if (pageSize.value === 'all') return sensitiveFiles.value
  const lim = Number(pageSize.value) || 10
  const start = (currentPage.value - 1) * lim
  return sensitiveFiles.value.slice(start, start + lim)
})

function sevTextClass(sev) {
  if (sev === 'high') return 'text-rose-400'
  if (sev === 'average') return 'text-orange-400'
  return 'text-amber-400'
}

function sevDotClass(sev) {
  if (sev === 'high') return 'bg-rose-500'
  if (sev === 'average') return 'bg-orange-400'
  return 'bg-amber-400'
}

function formatBytes(b) {
  const n = Number(b || 0)
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / (1024 * 1024)).toFixed(1)} MB`
}

function parentDir(p) {
  const idx = String(p || '').lastIndexOf('/')
  return idx > 0 ? p.slice(0, idx) : '/'
}
</script>
