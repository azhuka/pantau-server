<template>
  <div v-if="isOpen" class="fixed inset-0 z-[100030] bg-black/85 flex items-center justify-center p-4 select-none">
    <div class="noc-panel rounded-xl max-w-4xl w-full max-h-[88vh] flex flex-col shadow-2xl border border-noc-border-strong bg-noc-surface text-noc-text overflow-hidden">
      <!-- Header -->
      <div class="flex items-center justify-between border-b border-noc-border px-5 py-3.5 shrink-0 gap-2 bg-noc-surface">
        <div class="flex items-center gap-2 text-noc-accent font-bold text-xs uppercase tracking-wider min-w-0">
          <svg class="w-4 h-4 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
            <circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/>
          </svg>
          <span class="truncate">{{ title }}</span>
          <span v-if="metaLabel" class="text-[10px] font-normal text-noc-muted normal-case truncate">({{ metaLabel }})</span>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <button
            v-if="allowRefresh"
            type="button"
            @click="$emit('refresh')"
            :disabled="loading"
            :style="loading ? 'opacity: 0.38; cursor: not-allowed;' : ''"
            class="px-2.5 py-1 rounded-md bg-cyan-950/70 border border-cyan-500/40 text-cyan-200 hover:bg-cyan-900/70 text-[11px] font-bold transition cursor-pointer"
            title="Re-analyze using the latest host telemetry and incident context"
          >
            {{ loading ? 'Analyzing...' : 'Re-analyze' }}
          </button>
          <button
            type="button"
            @click="$emit('close')"
            class="p-1.5 text-noc-muted hover:text-noc-text rounded-md hover:bg-noc-card transition-colors cursor-pointer"
            title="Close"
            aria-label="Close"
          >
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
            </svg>
          </button>
        </div>
      </div>

      <!-- Body -->
      <div class="p-5 overflow-y-auto space-y-3 text-xs">
        <div v-if="errorMsg" class="p-3 rounded bg-rose-950/50 border border-rose-800 text-rose-300">
          {{ errorMsg }}
        </div>

        <div v-if="loading && !analysis" class="p-4 rounded bg-noc-void border border-gray-800 text-gray-400">
          Gathering redacted telemetry and generating AI advisory...
        </div>

        <div v-if="analysis" class="space-y-3">
          <p v-if="analysis.summary" class="text-gray-200 leading-relaxed bg-noc-void p-3 rounded border border-cyan-900/40 select-text">
            {{ analysis.summary }}
          </p>

          <div v-if="analysis.root_causes?.length" class="space-y-1.5">
            <div class="text-[10px] font-bold uppercase text-amber-400">Key Findings &amp; Root Causes</div>
            <div v-for="(rc, idx) in analysis.root_causes" :key="idx" class="p-2.5 rounded bg-noc-void border border-gray-800 space-y-1">
              <div class="flex items-center gap-2">
                <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase" :class="likelihoodClass(rc.likelihood)">{{ rc.likelihood }}</span>
                <span class="text-gray-200 font-semibold">{{ rc.cause }}</span>
              </div>
              <div v-if="rc.evidence" class="text-[11px] text-gray-400 select-text">Evidence: {{ rc.evidence }}</div>
            </div>
          </div>

          <div v-if="analysis.impacts?.length" class="space-y-1">
            <div class="text-[10px] font-bold uppercase text-rose-400">Operational Impacts</div>
            <ul class="list-disc list-inside text-gray-300 space-y-0.5 text-[11px] bg-noc-void p-2.5 rounded border border-gray-800">
              <li v-for="(imp, idx) in analysis.impacts" :key="idx">{{ imp }}</li>
            </ul>
          </div>

          <div v-if="analysis.solutions?.length" class="space-y-1.5">
            <div class="text-[10px] font-bold uppercase text-emerald-400">Recommended Verification &amp; Next Steps</div>
            <div v-for="sol in analysis.solutions" :key="sol.order" class="p-2.5 rounded bg-noc-void border border-gray-800 space-y-1.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-gray-100 font-bold">{{ sol.order }}. {{ sol.title }}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase" :class="riskClass(sol.risk)">{{ sol.risk }} risk</span>
              </div>
              <div class="text-[11px] text-gray-300 leading-relaxed">{{ sol.steps }}</div>
              <div v-if="sol.suggested_command" class="mt-1">
                <div class="flex items-center justify-between text-[10px] text-gray-500 mb-0.5">
                  <span>Suggested Command (Manual Copy)</span>
                  <button type="button" @click="copyCmd(sol.suggested_command, sol.order)" class="text-cyan-400 hover:text-cyan-300 font-bold cursor-pointer">
                    {{ copiedOrder === sol.order ? 'Copied' : 'Copy' }}
                  </button>
                </div>
                <pre class="bg-noc-surface p-2 rounded text-cyan-300 border border-cyan-900/50 text-[11px] overflow-x-auto select-text">{{ sol.suggested_command }}</pre>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useModalEsc } from '../../utils/useModalEsc'
import { copyToClipboard } from '../../utils/clipboard'

const props = defineProps({
  isOpen: { type: Boolean, default: false },
  title: { type: String, default: 'AI Advisor' },
  loading: { type: Boolean, default: false },
  errorMsg: { type: String, default: '' },
  analysis: { type: Object, default: null },
  metaLabel: { type: String, default: '' },
  allowRefresh: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'refresh'])
useModalEsc(() => props.isOpen, () => emit('close'))

const copiedOrder = ref(null)

function likelihoodClass(lvl) {
  if (lvl === 'high') return 'bg-rose-950 text-rose-300 border border-rose-700/50'
  if (lvl === 'low') return 'bg-gray-900 text-gray-400 border border-gray-700'
  return 'bg-amber-950 text-amber-300 border border-amber-700/50'
}

function riskClass(risk) {
  if (risk === 'high') return 'bg-rose-950 text-rose-300 border border-rose-700/50'
  if (risk === 'medium') return 'bg-amber-950 text-amber-300 border border-amber-700/50'
  return 'bg-emerald-950 text-emerald-300 border border-emerald-700/50'
}

async function copyCmd(cmd, order) {
  if (await copyToClipboard(cmd)) {
    copiedOrder.value = order
    setTimeout(() => {
      if (copiedOrder.value === order) copiedOrder.value = null
    }, 1500)
  }
}
</script>
