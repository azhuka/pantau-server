<template>
  <Teleport to="body">
    <div v-if="target" v-show="!isMinimized" class="fixed inset-0 z-[100020] bg-black/75 flex items-center justify-center p-4 font-mono">
      <div class="w-full max-w-5xl max-h-[85vh] flex flex-col rounded-xl bg-noc-surface border border-noc-border-strong shadow-2xl overflow-hidden">
        <!-- 1. Header: Identity + Live Tail, Refresh, Copy, Download, Open in Logs Tab, Close -->
        <div class="flex items-center justify-between px-4 py-3 border-b border-cyan-500/20 bg-noc-void flex-wrap gap-2">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="w-2 h-2 rounded-full" :class="liveTail && serverOnline ? 'bg-emerald-400' : 'bg-gray-500'"></span>
            <h3 class="text-xs font-bold text-gray-100 uppercase tracking-wider">
              Service Logs: <span class="text-cyan-300">{{ displayTitle }}</span>
            </h3>
            <span v-if="target.status" class="px-2 py-0.5 rounded text-[10px] uppercase font-bold" :class="statusBadgeClass">
              {{ target.status }}
            </span>
            <span v-if="target.port" class="px-2 py-0.5 rounded text-[10px] font-bold bg-cyan-950 text-cyan-300 border border-cyan-800/60">
              Port {{ target.port }}
            </span>
          </div>

          <div class="flex items-center gap-1.5 flex-wrap">
            <!-- Log Analysis -->
            <button
              type="button"
              @click="analyzeServiceLogs"
              :disabled="isViewer || filteredLines.length === 0 || aiLoading"
              :title="isViewer ? 'Viewer accounts cannot trigger log analysis' : (filteredLines.length === 0 ? 'No visible log lines available to analyze' : 'Analyze visible service log lines for failures, warnings, and remediation steps')"
              class="px-2.5 h-[26px] rounded bg-cyan-950/70 hover:bg-cyan-900/80 border border-cyan-500/40 text-cyan-200 text-[11px] font-bold inline-flex items-center gap-1.5 cursor-pointer transition disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
                <circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/>
              </svg>
              <span>{{ aiLoading ? 'Analyzing...' : 'Analysis' }}</span>
            </button>

            <!-- Live Tail Toggle -->
            <button
              type="button"
              @click="toggleLiveTail"
              class="px-2.5 h-[26px] rounded border text-[11px] font-bold inline-flex items-center gap-1.5 cursor-pointer transition"
              :class="liveTail ? 'bg-emerald-950/70 border-emerald-600/60 text-emerald-300' : 'bg-gray-900 border-gray-700 text-gray-400 hover:text-white'"
              title="Toggle automatic Live Tail (4s interval)"
            >
              <span class="w-1.5 h-1.5 rounded-full" :class="liveTail ? 'bg-emerald-400' : 'bg-gray-500'"></span>
              <span>Live Tail: {{ liveTail ? 'ON' : 'PAUSED' }}</span>
            </button>

            <!-- Refresh -->
            <button
              type="button"
              @click="fetchLogs(false)"
              :disabled="fetching || !serverOnline"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              :title="serverOnline ? 'Refresh log output now' : 'Host is offline'"
             :aria-label="serverOnline ? 'Refresh log output now' : 'Host is offline'">
              <svg class="w-3.5 h-3.5" :class="{ 'animate-spin': fetching }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
            </button>

            <!-- Copy Raw Logs -->
            <button
              type="button"
              @click="copyLogs"
              :disabled="filteredLines.length === 0"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              :title="copied ? 'Copied to clipboard!' : 'Copy visible logs to clipboard'"
             :aria-label="copied ? 'Copied to clipboard!' : 'Copy visible logs to clipboard'">
              <svg v-if="!copied" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
              <svg v-else class="w-3.5 h-3.5 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
            </button>

            <!-- Download -->
            <button
              type="button"
              @click="downloadLogs"
              :disabled="filteredLines.length === 0"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              title="Download visible log lines (.log)"
             aria-label="Download visible log lines (.log)">
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            </button>

            <!-- Open in Full Logs Tab -->
            <button
              type="button"
              @click="openInFullTab"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer"
              title="Open in full Logs tab"
             aria-label="Open in full Logs tab">
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
            </button>

            <!-- Minimize -->
            <button
              type="button"
              @click="minimize"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-400 hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer"
              title="Minimize"
              aria-label="Minimize"
            >
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="5" y1="12" x2="19" y2="12"/></svg>
            </button>

            <!-- Close -->
            <button
              type="button"
              @click="$emit('close')"
              class="w-[26px] h-[26px] rounded bg-gray-900 hover:bg-rose-950 border border-gray-700 text-gray-400 hover:text-rose-300 inline-flex items-center justify-center cursor-pointer"
              title="Close service log console"
             aria-label="Close service log console">
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
        </div>

        <!-- 2. Contextual Log Sources Bar -->
        <div v-if="contextualSources.length > 1" class="px-4 py-2 border-b border-gray-800/80 bg-noc-void flex items-center gap-2 flex-wrap">
          <span class="text-[10px] uppercase font-bold text-gray-400 tracking-wider">Sources:</span>
          <button
            v-for="src in contextualSources"
            :key="src.id"
            type="button"
            @click="selectSource(src.id)"
            class="px-2.5 py-1 rounded text-[11px] font-semibold border transition cursor-pointer"
            :class="selectedSource === src.id ? 'bg-cyan-950 text-cyan-200 border-cyan-500/60' : 'bg-gray-900 text-gray-400 border-gray-700 hover:text-white'"
            :title="src.desc"
          >
            {{ src.label }}
          </button>
        </div>

        <!-- 3. Filter Controls -->
        <div class="px-4 py-2 border-b border-gray-800/80 flex items-center justify-between flex-wrap gap-2 text-xs">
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
              <svg class="w-3.5 h-3.5 text-gray-500 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
              <input v-model="search" type="search" placeholder="Filter log lines..." />
            </div>
          </div>
          <span class="text-[11px] text-cyan-300">{{ filteredLines.length }} / {{ rawLines.length }} lines</span>
        </div>

        <!-- 4. Log Viewport -->
        <div ref="viewportRef" @scroll="handleScroll" class="flex-1 overflow-y-auto bg-noc-void p-2 min-h-[280px]">
          <div v-if="filteredLines.length === 0" class="py-12 text-center text-xs text-gray-400">
            {{ fetching ? 'Loading logs...' : (rawLines.length === 0 ? 'No log entries returned for this source.' : 'No log lines match the active filter.') }}
          </div>
          <div v-for="entry in filteredLines" :key="entry.num" class="noc-log-row">
            <div class="noc-log-num">{{ entry.num }}</div>
            <div class="noc-log-line" :class="lineColorClass(entry.text)">{{ entry.text }}</div>
          </div>
        </div>

        <!-- 5. Statusbar Footer -->
        <div class="px-4 py-2 border-t border-cyan-500/20 bg-noc-void flex items-center justify-between flex-wrap gap-2 text-[11px] text-gray-400">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="w-2 h-2 rounded-full" :class="fetching ? 'bg-amber-400' : 'bg-emerald-400'"></span>
            <span class="font-semibold text-gray-200">{{ pollStatus || (liveTail ? 'Ready' : 'Paused') }}</span>
            <span>·</span>
            <span>{{ filteredLines.length }} lines</span>
            <span>·</span>
            <span>Target: <strong class="text-cyan-300">{{ activeSourceDesc }}</strong></span>
          </div>
          <div class="flex items-center gap-2.5">
            <button
              v-if="userScrolledUp"
              type="button"
              @click="jumpToLatest"
              class="px-2 py-0.5 rounded bg-cyan-950/70 border border-cyan-500/40 text-cyan-300 hover:text-white text-[10px] font-bold cursor-pointer inline-flex items-center gap-1"
            >
              <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>
              <span>Jump to Latest</span>
            </button>
            <span class="text-gray-500">Auto Tail 4s</span>
          </div>
        </div>
      </div>
    </div>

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
  </Teleport>
</template>

<script setup>
import { useModalEsc } from '../../../utils/useModalEsc'
import { useModalMinimize } from '../../../utils/useModalMinimize'
import { useServiceLogModal } from '../../../utils/useServiceLogModal'
import { useAiAdvisoryModal } from '../../../utils/useAiAdvisoryModal'
import AiAdvisoryModal from '../../common/AiAdvisoryModal.vue'
import NocSelect from '../../common/NocSelect.vue'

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
  displayTitle, statusBadgeClass, contextualSources, activeSourceDesc,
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

useModalEsc(() => Boolean(props.target) && !isMinimized.value && !aiOpen.value, () => emit('close'))
</script>
