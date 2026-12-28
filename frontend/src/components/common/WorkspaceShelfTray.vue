<script setup>
import { useI18n } from '../../i18n'

const { t } = useI18n()

defineProps({
  workspaceHost: { type: Object, default: null },
})

const emit = defineEmits(['restore', 'close'])
</script>

<template>
  <div class="pointer-events-auto bg-noc-card border border-cyan-500/50 rounded-xl shadow-lg p-2 px-4 flex items-center gap-3 transition-all hover:border-cyan-400 group select-none">
    <button type="button" class="flex items-center gap-2.5 cursor-pointer text-left bg-transparent border-0 p-0" @click="emit('restore')" :title="t('tooltip_shelf_open')" :aria-label="t('tooltip_shelf_open')">
      <svg class="w-4 h-4 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <rect width="20" height="14" x="2" y="3" rx="2"/>
        <line x1="8" y1="21" x2="16" y2="21"/>
        <line x1="12" y1="17" x2="12" y2="21"/>
      </svg>
      <div>
        <div class="text-xs font-bold text-gray-100 font-mono flex items-center gap-1.5">
          <span class="w-2 h-2 rounded-full" :class="workspaceHost?.is_online ? 'bg-emerald-400' : 'bg-rose-500'"></span>
          <span>{{ workspaceHost?.hostname || 'Server' }}</span>
          <span class="text-xs text-cyan-300 font-semibold">({{ workspaceHost?.ip_address }})</span>
        </div>
        <div class="text-xs text-gray-400 font-medium">{{ t('shelf_title') }}</div>
      </div>
    </button>

    <div class="flex items-center gap-1.5 border-l border-gray-700/80 pl-2.5 font-mono">
      <button
        @click="emit('restore')"
        class="p-1 px-2 rounded bg-cyan-950/80 border border-cyan-600/50 text-cyan-300 hover:bg-cyan-800 hover:text-white text-xs transition cursor-pointer font-bold inline-flex items-center gap-1"
        :title="t('shelf_restore')"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect width="18" height="18" x="3" y="3" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/>
        </svg>
        <span>{{ t('shelf_restore') }}</span>
      </button>
      <button
        @click="emit('close')"
        class="w-7 h-7 flex items-center justify-center rounded text-gray-400 hover:text-rose-400 hover:bg-rose-950/40 text-xs transition cursor-pointer font-bold"
        :title="t('shelf_close')"
        :aria-label="t('shelf_close')"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
          <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
        </svg>
      </button>
    </div>
  </div>
</template>
