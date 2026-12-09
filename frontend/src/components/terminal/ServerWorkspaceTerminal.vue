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
  border: 1px solid #30363d;
  background: #0d1117;
  transition: all 0.2s ease;
}

.real-terminal-screen {
  padding: 10px 14px !important;
  background: #0d1117 !important;
  box-sizing: border-box;
  overflow: hidden !important;
  position: relative;
}

.real-terminal-screen :deep(.xterm) {
  height: 100%;
}

.real-terminal-screen :deep(.xterm-viewport) {
  overflow-y: auto !important;
}

.real-terminal-screen :deep(.xterm-viewport::-webkit-scrollbar) {
  width: 8px;
}

.real-terminal-screen :deep(.xterm-viewport::-webkit-scrollbar-track) {
  background: #0d1117;
}

.real-terminal-screen :deep(.xterm-viewport::-webkit-scrollbar-thumb) {
  background: #30363d;
  border-radius: 4px;
}

.real-terminal-screen :deep(.xterm-viewport::-webkit-scrollbar-thumb:hover) {
  background: #484f58;
}

.terminal-resize-handle {
  height: 10px;
  background: #161b22;
  border-top: 1px solid #30363d;
  border-radius: 0 0 8px 8px;
  cursor: ns-resize;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.15s;
}

.terminal-resize-handle:hover,
.terminal-resize-handle.is-resizing {
  background: #21262d;
  border-color: #58a6ff;
}

.resize-grip {
  width: 36px;
  height: 3px;
  border-radius: 2px;
  background: #484f58;
}

.terminal-resize-handle:hover .resize-grip,
.terminal-resize-handle.is-resizing .resize-grip {
  background: #58a6ff;
}

.terminal-window.is-fullscreen {
  position: fixed !important;
  inset: 0 !important;
  top: 0 !important;
  left: 0 !important;
  right: 0 !important;
  bottom: 0 !important;
  width: 100vw !important;
  height: 100vh !important;
  max-width: 100vw !important;
  max-height: 100vh !important;
  margin: 0 !important;
  border-radius: 0 !important;
  border: none !important;
  z-index: 99999 !important;
  display: flex !important;
  flex-direction: column !important;
  box-shadow: none !important;
  background: #0d1117 !important;
}

.terminal-window.is-fullscreen :deep(.terminal-titlebar) {
  flex: 0 0 42px !important;
  height: 42px !important;
  padding: 0 14px !important;
  background: #161b22 !important;
  border-bottom: 1px solid #30363d !important;
  border-radius: 0 !important;
  box-sizing: border-box !important;
}

.terminal-window.is-fullscreen .real-terminal-screen {
  flex: 1 1 auto !important;
  width: 100% !important;
  height: calc(100vh - 42px) !important;
  max-height: calc(100vh - 42px) !important;
  border-radius: 0 !important;
  padding: 10px 14px !important;
  box-sizing: border-box !important;
  background: #0d1117 !important;
  overflow: hidden !important;
}
</style>
