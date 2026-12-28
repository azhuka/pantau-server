<template>
  <NocModal
    :open="isOpen"
    :title="metaLabel ? `${title} (${metaLabel})` : title"
    size="xl"
    z-index-class="z-[100030]"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v3a3 3 0 0 1-3 3h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1-3-3v-3a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
        <circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/>
      </svg>
    </template>

    <template #header-extra>
      <NocButton
        v-if="allowRefresh"
        variant="secondary"
        :loading="loading"
        title="Re-analyze using the latest host telemetry and incident context"
        @click="$emit('refresh')"
      >
        {{ loading ? 'Analyzing...' : 'Re-analyze' }}
      </NocButton>
    </template>

    <div class="space-y-3 text-xs">
      <div v-if="errorMsg" class="p-3 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)]">
        {{ errorMsg }}
      </div>

      <div v-if="loading && !analysis" class="p-4 rounded bg-noc-void border border-noc-border text-noc-muted">
        Gathering redacted telemetry and generating AI advisory...
      </div>

      <div v-if="analysis" class="space-y-3">
        <p v-if="analysis.summary" class="text-noc-text leading-relaxed bg-noc-void p-3 rounded border border-noc-border select-text">
          {{ analysis.summary }}
        </p>

        <div v-if="analysis.root_causes?.length" class="space-y-1.5">
          <div class="text-[10px] font-bold uppercase text-[var(--status-warn-text)]">Key Findings &amp; Root Causes</div>
          <div v-for="(rc, idx) in analysis.root_causes" :key="idx" class="p-2.5 rounded bg-noc-void border border-noc-border space-y-1">
            <div class="flex items-center gap-2">
              <NocBadge :variant="levelVariant(rc.likelihood)" dot class="uppercase">{{ rc.likelihood }}</NocBadge>
              <span class="text-noc-text font-semibold">{{ rc.cause }}</span>
            </div>
            <div v-if="rc.evidence" class="text-[11px] text-noc-muted select-text">Evidence: {{ rc.evidence }}</div>
          </div>
        </div>

        <div v-if="analysis.impacts?.length" class="space-y-1">
          <div class="text-[10px] font-bold uppercase text-[var(--status-danger-text)]">Operational Impacts</div>
          <ul class="list-disc list-inside text-noc-sub space-y-0.5 text-[11px] bg-noc-void p-2.5 rounded border border-noc-border">
            <li v-for="(imp, idx) in analysis.impacts" :key="idx">{{ imp }}</li>
          </ul>
        </div>

        <div v-if="analysis.solutions?.length" class="space-y-1.5">
          <div class="text-[10px] font-bold uppercase text-[var(--status-ok-text)]">Recommended Verification &amp; Next Steps</div>
          <div v-for="sol in analysis.solutions" :key="sol.order" class="p-2.5 rounded bg-noc-void border border-noc-border space-y-1.5">
            <div class="flex items-center justify-between gap-2">
              <span class="text-noc-text font-bold">{{ sol.order }}. {{ sol.title }}</span>
              <NocBadge :variant="riskVariant(sol.risk)" class="uppercase">{{ sol.risk }} risk</NocBadge>
            </div>
            <div class="text-[11px] text-noc-sub leading-relaxed">{{ sol.steps }}</div>
            <div v-if="sol.suggested_command" class="mt-1">
              <div class="flex items-center justify-between text-[10px] text-noc-muted mb-0.5">
                <span>Suggested Command (Manual Copy)</span>
                <button type="button" @click="copyCmd(sol.suggested_command, sol.order)" class="text-noc-accent hover:underline font-bold cursor-pointer">
                  {{ copiedOrder === sol.order ? 'Copied' : 'Copy' }}
                </button>
              </div>
              <pre class="bg-noc-surface p-2 rounded text-noc-accent border border-noc-border text-[11px] overflow-x-auto select-text">{{ sol.suggested_command }}</pre>
            </div>
          </div>
        </div>
      </div>
    </div>
  </NocModal>
</template>

<script setup>
import { ref } from 'vue'
import { copyToClipboard } from '../../utils/clipboard'
import NocModal from './NocModal.vue'
import NocButton from './NocButton.vue'
import NocBadge from './NocBadge.vue'

defineProps({
  isOpen: { type: Boolean, default: false },
  title: { type: String, default: 'AI Advisor' },
  loading: { type: Boolean, default: false },
  errorMsg: { type: String, default: '' },
  analysis: { type: Object, default: null },
  metaLabel: { type: String, default: '' },
  allowRefresh: { type: Boolean, default: false },
})

defineEmits(['close', 'refresh'])

const copiedOrder = ref(null)

function levelVariant(lvl) {
  if (lvl === 'high') return 'danger'
  if (lvl === 'low') return 'neutral'
  return 'warning'
}

function riskVariant(risk) {
  if (risk === 'high') return 'danger'
  if (risk === 'medium') return 'warning'
  return 'ok'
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
