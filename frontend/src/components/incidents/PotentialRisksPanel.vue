<template>
  <section v-if="risks.length > 0" class="rounded-xl bg-noc-surface border border-amber-800/50 overflow-hidden shadow-lg">
    <button
      type="button"
      class="w-full px-4 py-2.5 bg-amber-950/25 border-b border-amber-900/40 flex items-center justify-between text-left cursor-pointer hover:bg-amber-950/35 transition"
      @click="expanded = !expanded"
    >
      <div class="flex items-center gap-2">
        <svg class="w-4 h-4 text-amber-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/>
          <line x1="12" y1="9" x2="12" y2="13"/>
          <line x1="12" y1="17" x2="12.01" y2="17"/>
        </svg>
        <span class="text-xs font-bold uppercase tracking-wider text-amber-300">Early Warnings</span>
        <span class="px-1.5 py-0.5 rounded bg-amber-950 border border-amber-700/60 text-amber-200 text-[10px] font-bold">
          {{ risks.length }}
        </span>
      </div>
      <svg
        class="w-4 h-4 text-amber-300/80 transition-transform"
        :class="{ 'rotate-180': expanded }"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
      >
        <polyline points="6 9 12 15 18 9"/>
      </svg>
    </button>

    <div v-if="expanded" class="divide-y divide-gray-800/70">
      <div
        v-for="(r, idx) in risks"
        :key="`${r.server_id}-${r.risk_key || r.risk_type}-${idx}`"
        class="px-4 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 hover:bg-noc-void/60 transition cursor-pointer"
        @click="$emit('open-workspace', { server_id: r.server_id, tab: r.workspace_tab || 'overview' })"
      >
        <div class="space-y-0.5 min-w-0">
          <div class="flex items-center gap-2 flex-wrap">
            <span
              class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase border"
              :class="r.severity === 'warning' ? 'bg-amber-950/80 text-amber-300 border-amber-700/60' : 'bg-sky-950/80 text-sky-300 border-sky-700/60'"
            >
              {{ r.severity }}
            </span>
            <span class="text-xs font-bold text-cyan-300">{{ r.hostname }}</span>
            <span class="text-xs font-semibold text-gray-100">{{ r.title }}</span>
          </div>
          <div class="text-[11px] text-gray-400">{{ r.detail }}</div>
        </div>
        <div class="flex items-center gap-2.5 shrink-0">
          <div class="text-[11px] text-emerald-300/90 sm:text-right max-w-md">
            {{ r.recommendation }}
          </div>
          <button
            v-if="canManage && r.risk_key"
            type="button"
            class="w-[26px] h-[26px] rounded-[4px] bg-noc-void border border-noc-border hover:border-amber-600/70 text-noc-sub hover:text-amber-300 flex items-center justify-center transition cursor-pointer shrink-0"
            title="Snooze warning for 24 hours"
            @click.stop="$emit('dismiss-risk', r)"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18.36 6.64A9 9 0 1 1 5.64 19.36"/><polyline points="12 7 12 12 15 15"/><line x1="2" y1="2" x2="22" y2="22"/>
            </svg>
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  risks: { type: Array, default: () => [] },
  canManage: { type: Boolean, default: false },
})

defineEmits(['open-workspace', 'dismiss-risk'])

const expanded = ref(true)
</script>
