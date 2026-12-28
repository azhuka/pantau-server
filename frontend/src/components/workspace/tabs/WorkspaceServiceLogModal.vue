<template>
  <NocModal
    :open="Boolean(target)"
    :title="target ? `Service Logs: ${displayTitle}` : ''"
    :subtitle="target?.port ? `Port ${target.port}${target?.status ? ` · ${target.status.toUpperCase()}` : ''}` : (target?.status ? target.status.toUpperCase() : '')"
    size="2xl"
    z-index-class="z-[100020]"
    minimizable
    :minimized="isMinimized"
    :esc-enabled="!aiOpen"
    close-label="Close service log console"
    @minimize="minimize"
    @close="$emit('close')"
  >
    <template #icon>
      <span class="w-2 h-2 rounded-full shrink-0" :class="liveTail && serverOnline ? 'bg-emerald-400' : 'bg-gray-500'"></span>
    </template>

    <template #header-extra>
      <NocButton
        variant="secondary"
        :disabled="isViewer || filteredLines.length === 0 || aiLoading"
        :disabled-reason="isViewer ? 'Viewer accounts cannot trigger log analysis' : 'No visible log lines available to analyze'"
        title="Analyze visible service log lines for failures, warnings, and remediation steps"
        @click="analyzeServiceLogs"
      >
        <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
          <circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/>
        </svg>
        <span>{{ aiLoading ? 'Analyzing...' : 'Analysis' }}</span>
      </NocButton>

      <NocButton
        :variant="liveTail ? 'primary' : 'secondary'"
        title="Toggle automatic Live Tail (4s interval)"
        @click="toggleLiveTail"
      >
        <span class="w-1.5 h-1.5 rounded-full" :class="liveTail ? 'bg-emerald-400' : 'bg-gray-500'"></span>
        <span>Live Tail: {{ liveTail ? 'ON' : 'PAUSED' }}</span>
      </NocButton>

      <NocButton
        size="icon"
        variant="secondary"
        :disabled="fetching || !serverOnline"
        :disabled-reason="serverOnline ? 'Refreshing logs...' : 'Host is offline'"
        title="Refresh log output now"
        aria-label="Refresh log output now"
        @click="fetchLogs(false)"
      >
        <svg class="w-3.5 h-3.5" :class="{ 'animate-spin': fetching }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
      </NocButton>

      <NocButton
        size="icon"
        variant="secondary"
        :disabled="filteredLines.length === 0"
        disabled-reason="No visible log lines to copy"
        :title="copied ? 'Copied to clipboard!' : 'Copy visible logs to clipboard'"
        :aria-label="copied ? 'Copied to clipboard!' : 'Copy visible logs to clipboard'"
        @click="copyLogs"
      >
        <svg v-if="!copied" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
        <svg v-else class="w-3.5 h-3.5 text-[var(--status-ok-text)]" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>
      </NocButton>

      <NocButton
        size="icon"
        variant="secondary"
        :disabled="filteredLines.length === 0"
        disabled-reason="No visible log lines to download"
        title="Download visible log lines (.log)"
        aria-label="Download visible log lines (.log)"
        @click="downloadLogs"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
      </NocButton>

      <NocButton
        size="icon"
        variant="secondary"
        title="Open in full Logs tab"
        aria-label="Open in full Logs tab"
        @click="openInFullTab"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
      </NocButton>
    </template>

    <template #subheader>
      <div v-if="contextualSources.length > 1" class="px-4 py-2 border-b border-noc-border bg-noc-void flex items-center gap-2 flex-wrap">
        <span class="text-[10px] uppercase font-bold text-noc-muted tracking-wider">Sources:</span>
        <button
          v-for="src in contextualSources"
          :key="src.id"
          type="button"
          @click="selectSource(src.id)"
          class="px-2.5 py-1 rounded text-[11px] font-semibold border transition cursor-pointer"
          :class="selectedSource === src.id ? 'bg-noc-accent/15 text-noc-accent border-noc-accent/60' : 'bg-noc-surface text-noc-muted border-noc-border hover:text-noc-text'"
          :title="src.desc"
        >
          {{ src.label }}
        </button>
      </div>

      <div class="px-4 py-2 border-b border-noc-border bg-noc-surface flex items-center justify-between flex-wrap gap-2 text-xs">
        <div class="flex items-center gap-2 flex-wrap">
          <NocSelect
            :model-value="lineLimit"
            @update:model-value="(val) => { lineLimit = Number(val); fetchLogs(false) }"
            aria-label="Log Line Limit"
            :options="[
              { value: 50, label: '50 Lines' },
              { value: 100, label: '100 Lines' },
              { value: 200, label: '200 Lines' },
              { value: 500, label: '500 Lines' },
              { value: 1000, label: '1000 Lines' },
            ]"
          />
          <NocSelect
            v-model="levelFilter"
            aria-label="Log Level Filter"
            :options="[
              { value: 'all', label: 'All Levels' },
              { value: 'err', label: 'Error / Critical' },
              { value: 'warn', label: 'Warning' },
              { value: 'http_err', label: 'HTTP 4xx / 5xx' },
              { value: 'info', label: 'Info / Notice' },
            ]"
          />
          <div class="noc-filter-search-box">
            <svg class="w-3.5 h-3.5 text-noc-muted shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input v-model="search" type="search" placeholder="Filter log lines..." />
          </div>
        </div>
        <span class="text-[11px] text-noc-accent">{{ filteredLines.length }} / {{ rawLines.length }} lines</span>
      </div>
    </template>

    <div ref="viewportRef" @scroll="handleScroll" class="bg-noc-void p-2 min-h-[280px] -m-4">
      <div v-if="filteredLines.length === 0" class="py-12 text-center text-xs text-noc-muted">
        {{ fetching ? 'Loading logs...' : (rawLines.length === 0 ? 'No log entries returned for this source.' : 'No log lines match the active filter.') }}
      </div>
      <div v-for="entry in filteredLines" :key="entry.num" class="noc-log-row">
        <div class="noc-log-num">{{ entry.num }}</div>
        <div class="noc-log-line" :class="lineColorClass(entry.text)">{{ entry.text }}</div>
      </div>
    </div>

    <template #footer>
      <div class="w-full flex items-center justify-between flex-wrap gap-2 text-[11px] text-noc-muted">
        <div class="flex items-center gap-2 flex-wrap">
          <span class="w-2 h-2 rounded-full" :class="fetching ? 'bg-amber-400' : 'bg-emerald-400'"></span>
          <span class="font-semibold text-noc-text">{{ pollStatus || (liveTail ? 'Ready' : 'Paused') }}</span>
          <span>·</span>
          <span>{{ filteredLines.length }} lines</span>
          <span>·</span>
          <span>Target: <strong class="text-noc-accent">{{ activeSourceDesc }}</strong></span>
        </div>
        <div class="flex items-center gap-2.5">
          <NocButton v-if="userScrolledUp" variant="primary" @click="jumpToLatest">
            <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>
            <span>Jump to Latest</span>
          </NocButton>
          <span>Auto Tail 4s</span>
        </div>
      </div>
    </template>
  </NocModal>

  <AiAdvisoryModal
    :is-open="aiOpen"
    :title="`AI Service Log Analysis — ${displayTitle}`"
    :loading="aiLoading"
    :error-msg="aiError"
    :analysis="aiAnalysis"
    :meta-label="aiMeta"
    :allow-refresh="true"
    @close="closeAiModal"
    @refresh="analyzeServiceLogs"
  />
</template>

<script setup>
import { useModalMinimize } from '../../../utils/useModalMinimize'
import { useServiceLogModal } from '../../../utils/useServiceLogModal'
import { useAiAdvisoryModal } from '../../../utils/useAiAdvisoryModal'
import AiAdvisoryModal from '../../common/AiAdvisoryModal.vue'
import NocSelect from '../../common/NocSelect.vue'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  serverId: { type: [Number, String], default: null },
  serverOnline: { type: Boolean, default: false },
  isViewer: { type: Boolean, default: false },
  target: { type: Object, default: null },
  availableLogs: { type: Array, default: () => [] },
})

const emit = defineEmits(['close', 'open-full-tab'])

const {
  viewportRef, selectedSource, lineLimit, levelFilter, search,
  fetching, pollStatus, liveTail, userScrolledUp, copied,
  displayTitle, contextualSources, activeSourceDesc,
  rawLines, filteredLines,
  selectSource, toggleLiveTail, handleScroll, jumpToLatest,
  lineColorClass, fetchLogs, copyLogs, downloadLogs, openInFullTab,
} = useServiceLogModal({ props, emit })

const {
  isOpen: aiOpen,
  loading: aiLoading,
  errorMsg: aiError,
  analysis: aiAnalysis,
  metaLabel: aiMeta,
  runRequest: runAiRequest,
  closeModal: closeAiModal,
} = useAiAdvisoryModal()

function analyzeServiceLogs() {
  if (props.isViewer || !props.serverId || filteredLines.value.length === 0) return
  let logText = filteredLines.value.slice(-250).map(x => x.text).join('\n')
  if (logText.length > 11500) {
    logText = logText.slice(-11500)
  }
  runAiRequest(`/api/servers/${props.serverId}/ai-log-analyze`, {
    source: selectedSource.value || props.target?.unit || 'service',
    log_text: logText,
  })
}

const { isMinimized, minimize } = useModalMinimize({
  id: 'service-logs',
  isOpen: () => Boolean(props.target),
  title: () => `Service Logs: ${displayTitle.value || props.target?.unit || 'Service'}`,
  subtitle: () => (props.target?.port ? `Port ${props.target.port}` : (props.target?.status || 'Live Tail')),
  onClose: () => emit('close'),
})
</script>
