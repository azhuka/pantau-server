<template>
  <div
    v-if="isOpen"
    :class="minimized
      ? 'bg-noc-surface border-b border-cyan-500/30 flex flex-col overflow-hidden font-mono text-xs shrink-0'
      : 'fixed inset-0 z-[36000] flex items-center justify-center p-4 bg-black/80 select-none'"
  >
      <div
        :class="minimized
          ? 'w-full flex flex-col overflow-hidden'
          : 'w-full max-w-4xl bg-noc-surface border border-cyan-500/50 rounded-xl shadow-[0_24px_60px_rgba(0,0,0,0.92)] flex flex-col overflow-hidden font-mono text-xs'"
      >
        <!-- Header -->
        <div
          class="flex items-center justify-between px-4 bg-noc-surface border-b border-cyan-500/30"
          :class="minimized ? 'py-2' : 'py-3'"
        >
          <div class="flex items-center gap-2.5 min-w-0">
            <svg class="w-4 h-4 text-cyan-400 shrink-0" :class="isRunning ? 'animate-spin' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>
              <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 21h5v-5"/>
            </svg>
            <span class="font-bold text-gray-100 truncate">{{ modalTitle }}</span>
            <span v-if="hostname" class="text-[11px] px-1.5 py-0.5 rounded bg-cyan-950/70 border border-cyan-800/60 text-cyan-300 shrink-0">{{ hostname }}</span>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <span :class="badgeClass" class="px-2 py-0.5 rounded text-[11px] font-bold border">
              {{ statusLabel }}
            </span>
            <span class="px-2 py-0.5 rounded bg-gray-900 border border-gray-700 text-gray-300 text-[11px] tabular-nums">
              {{ elapsedFormatted }}
            </span>
            <button
              type="button"
              @click="minimized ? $emit('maximize') : $emit('minimize')"
              class="w-7 h-7 flex items-center justify-center rounded text-gray-300 hover:text-cyan-300 hover:bg-gray-800 cursor-pointer transition"
              :title="minimized ? 'Expand to modal' : 'Minimize to panel'"
              :aria-label="minimized ? 'Maximize' : 'Minimize'"
            >
              <svg v-if="minimized" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/>
                <line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/>
              </svg>
              <svg v-else class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <line x1="5" y1="12" x2="19" y2="12"/>
              </svg>
            </button>
            <button
              type="button"
              :disabled="isRunning"
              @click="!isRunning && $emit('close')"
              class="w-7 h-7 flex items-center justify-center rounded transition"
              :class="isRunning ? 'opacity-38 cursor-not-allowed text-gray-500' : 'text-gray-400 hover:text-white hover:bg-gray-800 cursor-pointer'"
              :title="isRunning ? 'Task still running. Minimize instead.' : 'Close'"
              aria-label="Close"
            >
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
              </svg>
            </button>
          </div>
        </div>

        <!-- xterm.js Live Output Viewport -->
        <div class="bg-noc-void p-2.5 overflow-hidden" :class="minimized ? 'h-[210px]' : 'h-[400px]'">
          <div ref="termContainerRef" class="w-full h-full"></div>
        </div>

        <!-- Footer -->
        <div
          class="flex items-center justify-between px-4 bg-noc-surface border-t border-cyan-500/20 gap-2"
          :class="minimized ? 'py-2' : 'py-2.5'"
        >
          <span class="text-[11px] text-gray-400 truncate">{{ footerNote }}</span>
          <div class="flex items-center gap-2 shrink-0">
            <button
              v-if="status === 'failed' && canSuggestFix"
              type="button"
              @click="$emit('trigger-fix')"
              class="px-3 py-1.5 rounded bg-rose-700 hover:bg-rose-600 text-white font-bold text-xs cursor-pointer transition"
            >
              Repair Packages (APT Fix)
            </button>
            <button
              v-if="status === 'success' && taskUnit === 'APT_UPDATE' && upgradableCount > 0"
              type="button"
              @click="$emit('trigger-upgrade')"
              class="px-3 py-1.5 rounded bg-amber-600 hover:bg-amber-500 text-white font-bold text-xs cursor-pointer transition flex items-center gap-1.5"
            >
              <span>Upgrade OS</span>
            </button>
            <button
              v-if="isUpgradeTask"
              type="button"
              :disabled="!canTriggerReboot"
              @click="canTriggerReboot && $emit('trigger-reboot')"
              class="px-3 py-1.5 rounded font-bold text-xs transition flex items-center gap-1.5"
              :class="canTriggerReboot ? 'bg-amber-600 hover:bg-amber-500 text-white cursor-pointer' : 'bg-gray-800 text-gray-500 opacity-38 cursor-not-allowed'"
              :title="rebootBtnTitle"
            >
              <span>Reboot Host</span>
            </button>
            <button
              type="button"
              :disabled="isRunning"
              @click="!isRunning && $emit('close')"
              class="px-3 py-1.5 rounded font-bold text-xs transition"
              :class="isRunning ? 'bg-gray-800 text-gray-500 opacity-38 cursor-not-allowed' : 'bg-gray-800 hover:bg-gray-700 text-gray-200 cursor-pointer'"
              :title="isRunning ? 'Task still running. Minimize instead.' : 'Close'"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
</template>

<script setup>
import { computed } from 'vue'
import 'xterm/css/xterm.css'
import { useModalEsc } from '../../utils/useModalEsc'
import { useAptTaskRunner } from '../../utils/useAptTaskRunner'

const props = defineProps({
  isOpen: Boolean,
  minimized: { type: Boolean, default: false },
  serverId: [Number, String],
  hostname: String,
  taskId: [Number, String],
  taskUnit: { type: String, default: 'APT_UPDATE' },
  taskDetail: { type: String, default: '' },
  startedAt: { type: [Number, String], default: null },
  canServerControl: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'minimize', 'maximize', 'completed', 'trigger-upgrade', 'trigger-fix', 'trigger-reboot'])

const {
  termContainerRef, status, isRunning, footerNote, upgradableCount,
  canSuggestFix, rebootRequired, modalTitle, statusLabel, badgeClass, elapsedFormatted,
} = useAptTaskRunner({ props, emit })

const isUpgradeTask = computed(() => ['APT_UPGRADE', 'APT_UPGRADE_INTERACT', 'APT_DIST_UPGRADE', 'PKG_UPGRADE'].includes(props.taskUnit))
const canTriggerReboot = computed(() => isUpgradeTask.value && !isRunning.value && status.value === 'success' && rebootRequired.value && props.canServerControl)
const rebootBtnTitle = computed(() => {
  if (isRunning.value) return 'Task still running'
  if (!props.canServerControl) return 'Insufficient permission (requires server control)'
  if (status.value !== 'success') return 'Upgrade did not complete successfully'
  if (!rebootRequired.value) return 'Reboot is not required'
  return 'Reboot host to apply updated packages'
})

useModalEsc(() => props.isOpen && !props.minimized && !isRunning.value, () => emit('close'))
</script>
