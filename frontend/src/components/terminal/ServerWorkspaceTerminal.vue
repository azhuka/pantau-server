<template>
  <Teleport to="body" :disabled="!isFullscreen">
    <div
      class="terminal-window transition-all duration-200"
      :class="isFullscreen ? 'is-fullscreen' : 'w-full my-3'"
    >
      <TerminalTitlebar
        :hostname="server?.hostname"
        :is-connected="isConnected"
        :is-fullscreen="isFullscreen"
        :lease-seconds="leaseSeconds"
        @request-lock="emit('request-lock')"
        @clear="clearScreen"
        @toggle-fullscreen="toggleFullscreen"
        @request-close="emit('request-close')"
      />

      <!-- TERMINAL SCREEN CANVAS -->
      <div
        ref="screenRef"
        class="real-terminal-screen"
        tabindex="0"
        :aria-label="t('term_title_default')"
        :style="isFullscreen ? {} : { height: `${terminalHeight}px`, maxHeight: '56vh' }"
      >
        <div ref="terminalContainerRef" class="w-full h-full"></div>
      </div>

      <!-- RESIZE GRIP HANDLE -->
      <div
        v-if="!isFullscreen"
        @mousedown="startResize"
        class="terminal-resize-handle"
        :class="{ 'is-resizing': isResizing }"
        :title="t('term_resize_handle_tooltip')"
      >
        <span class="resize-grip"></span>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import 'xterm/css/xterm.css'
import { useI18n } from '../../i18n'
import { useWorkspaceTerminal } from '../../utils/useWorkspaceTerminal'
import TerminalTitlebar from './TerminalTitlebar.vue'

const props = defineProps({
  server: { type: Object, required: true },
  leaseSeconds: { type: Number, default: 0 }
})

const emit = defineEmits(['request-close', 'request-lock', 'lease-expired'])
const { t } = useI18n()

const {
  screenRef,
  terminalContainerRef,
  isFullscreen,
  isConnected,
  isResizing,
  terminalHeight,
  clearScreen,
  toggleFullscreen,
  startResize,
  closeSession,
} = useWorkspaceTerminal(props, emit)

defineExpose({ closeSession })
</script>

<style scoped>
.terminal-window {
  border-radius: 8px;
  overflow: hidden;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
  border: 1px solid var(--border-default);
  background: var(--bg-void);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.real-terminal-screen {
  padding: 10px 14px;
  background: var(--bg-void);
  box-sizing: border-box;
  overflow: hidden;
  position: relative;
}

.real-terminal-screen :deep(.xterm) {
  height: 100%;
}

.real-terminal-screen :deep(.xterm .xterm-viewport) {
  overflow-y: auto;
}

.real-terminal-screen :deep(.xterm .xterm-viewport::-webkit-scrollbar) {
  width: 8px;
}

.real-terminal-screen :deep(.xterm .xterm-viewport::-webkit-scrollbar-track) {
  background: var(--bg-void);
}

.real-terminal-screen :deep(.xterm .xterm-viewport::-webkit-scrollbar-thumb) {
  background: var(--border-strong);
  border-radius: 4px;
}

.real-terminal-screen :deep(.xterm .xterm-viewport::-webkit-scrollbar-thumb:hover) {
  background: var(--text-muted);
}

.terminal-resize-handle {
  height: 10px;
  background: var(--bg-surface);
  border-top: 1px solid var(--border-default);
  border-radius: 0 0 8px 8px;
  cursor: ns-resize;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.terminal-resize-handle:hover,
.terminal-resize-handle.is-resizing {
  background: var(--bg-card-hover);
  border-color: var(--hud-accent);
}

.resize-grip {
  width: 36px;
  height: 3px;
  border-radius: 2px;
  background: var(--border-strong);
}

.terminal-resize-handle:hover .resize-grip,
.terminal-resize-handle.is-resizing .resize-grip {
  background: var(--hud-accent);
}

.terminal-window.is-fullscreen {
  position: fixed;
  inset: 0;
  width: 100vw;
  height: 100vh;
  max-width: 100vw;
  max-height: 100vh;
  margin: 0;
  border-radius: 0;
  border: none;
  z-index: 99999;
  display: flex;
  flex-direction: column;
  box-shadow: none;
  background: var(--bg-void);
}

.terminal-window.is-fullscreen :deep(.terminal-titlebar) {
  flex: 0 0 42px;
  height: 42px;
  padding: 0 14px;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-default);
  border-radius: 0;
  box-sizing: border-box;
}

.terminal-window.is-fullscreen .real-terminal-screen {
  flex: 1 1 auto;
  width: 100%;
  height: calc(100vh - 42px);
  max-height: calc(100vh - 42px);
  border-radius: 0;
  padding: 10px 14px;
  box-sizing: border-box;
  background: var(--bg-void);
  overflow: hidden;
}
</style>
