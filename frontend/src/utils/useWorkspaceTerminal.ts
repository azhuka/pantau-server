import { ref, onMounted, onUnmounted, nextTick, type Ref } from 'vue'
import { Terminal } from 'xterm'
import { FitAddon } from 'xterm-addon-fit'
import { useI18n } from '../i18n'
import { useToast } from './useToast'
import { copyToClipboard } from './clipboard'

export interface WorkspaceTerminalProps {
  server: { id: number; hostname?: string; ip_address?: string }
}

export type WorkspaceTerminalEmit = ((event: 'lease-expired') => void) | null

interface TerminalWsOutgoing {
  type: 'input' | 'resize' | 'close'
  data?: string
  cols?: number
  rows?: number
}

interface TerminalWsIncoming {
  type?: string
  data?: unknown
  busy?: boolean
}

function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err)
}

/**
 * Manages an xterm.js terminal instance, WebSocket PTY bridge, clipboard handling, and resize/fullscreen state.
 */
export function useWorkspaceTerminal(props: WorkspaceTerminalProps, emit: WorkspaceTerminalEmit = null) {
  const { t } = useI18n()
  const toast = useToast()

  const screenRef: Ref<HTMLElement | null> = ref(null)
  const terminalContainerRef: Ref<HTMLElement | null> = ref(null)
  const isFullscreen = ref(false)
  const isConnected = ref(false)
  const isResizing = ref(false)
  const terminalHeight = ref(320)

  let term: Terminal | null = null
  let fitAddon: FitAddon | null = null
  let ws: WebSocket | null = null
  let resizeObserver: ResizeObserver | null = null
  let fullscreenTimer: ReturnType<typeof setTimeout> | null = null
  let onContextMenuHandler: ((e: MouseEvent) => void) | null = null
  let onClickHandler: (() => void) | null = null

  function sendWs(payload: TerminalWsOutgoing): void {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(payload))
    }
  }

  function clearScreen(): void {
    if (!term) return
    term.clear()
    sendWs({ type: 'input', data: '\x15\x0c' })
    term.focus()
  }

  function toggleFullscreen(): void {
    isFullscreen.value = !isFullscreen.value
    document.body.style.overflow = isFullscreen.value ? 'hidden' : ''
    if (fullscreenTimer) clearTimeout(fullscreenTimer)
    nextTick(() => {
      fullscreenTimer = setTimeout(() => {
        fullscreenTimer = null
        if (fitAddon) fitAddon.fit()
        if (term) term.focus()
      }, 100)
    })
  }

  let activeMoveHandler: ((e: MouseEvent) => void) | null = null
  let activeUpHandler: (() => void) | null = null

  function cleanupResizeListeners(): void {
    if (activeMoveHandler) {
      window.removeEventListener('mousemove', activeMoveHandler)
      activeMoveHandler = null
    }
    if (activeUpHandler) {
      window.removeEventListener('mouseup', activeUpHandler)
      activeUpHandler = null
    }
    isResizing.value = false
    document.body.style.userSelect = ''
    document.body.style.cursor = ''
  }

  function startResize(e: MouseEvent): void {
    cleanupResizeListeners()
    isResizing.value = true
    const startY = e.clientY
    const startH = terminalHeight.value
    document.body.style.userSelect = 'none'
    document.body.style.cursor = 'ns-resize'

    activeMoveHandler = (moveEvent: MouseEvent) => {
      const delta = moveEvent.clientY - startY
      terminalHeight.value = Math.max(200, Math.min(window.innerHeight * 0.6, startH + delta))
      if (fitAddon) fitAddon.fit()
    }

    activeUpHandler = () => {
      cleanupResizeListeners()
      if (fitAddon) fitAddon.fit()
      if (term) term.focus()
    }

    window.addEventListener('mousemove', activeMoveHandler)
    window.addEventListener('mouseup', activeUpHandler)
  }

  function connectWs(): void {
    if (ws) {
      ws.onopen = null
      ws.onmessage = null
      ws.onerror = null
      ws.onclose = null
      try { ws.close() } catch { /* ignore */ }
      ws = null
    }
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${proto}//${window.location.host}/ws/servers/${props.server.id}/terminal`

    term?.write(`\x1b[90m[${t('term_connecting')}]\x1b[0m\r\n`)

    try {
      ws = new WebSocket(wsUrl)
    } catch (err: unknown) {
      term?.write(`\r\n\x1b[31m[WebSocket connection error: ${errorMessage(err)}]\x1b[0m\r\n`)
      return
    }

    ws.onopen = () => {
      isConnected.value = true
      if (fitAddon) fitAddon.fit()
      if (term) {
        sendWs({ type: 'resize', cols: term.cols, rows: term.rows })
        term.focus()
      }
    }

    ws.onmessage = (event: MessageEvent<string>) => {
      try {
        const msg = JSON.parse(event.data) as TerminalWsIncoming
        if (msg.type === 'stdout' && msg.data) {
          const sanitized = typeof msg.data === 'string'
            ? msg.data.replace(/\x1b\[c|\x1b\[0c|\x1b\[>c|\x1b\[>0c|\x1b\[>q/g, '')
            : String(msg.data)
          if (sanitized && term) term.write(sanitized)
        }
      } catch {
        if (term) term.write(event.data)
      }
    }

    ws.onclose = (event: CloseEvent) => {
      isConnected.value = false
      if (term) term.write(`\r\n\x1b[90m[${t('term_session_closed')}]\x1b[0m\r\n`)
      if (event?.code === 4403 && emit) emit('lease-expired')
    }
  }

  function initTerminal(): void {
    if (!terminalContainerRef.value || term) return

    const instance = new Terminal({
      cursorBlink: true,
      cursorStyle: 'block',
      drawBoldTextInBrightColors: true,
      fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace',
      fontSize: 13,
      lineHeight: 1.25,
      theme: {
        background: '#0d1117', foreground: '#c9d1d9', cursor: '#58a6ff',
        selectionBackground: 'rgba(56, 139, 253, 0.4)',
        black: '#484f58', red: '#ff7b72', green: '#3fb950', yellow: '#d29922',
        blue: '#58a6ff', magenta: '#bc8cff', cyan: '#39c5cf', white: '#b1bac4',
        brightBlack: '#6e7681', brightRed: '#ffa198', brightGreen: '#56d364', brightYellow: '#e3b341',
        brightBlue: '#79c0ff', brightMagenta: '#d2a8ff', brightCyan: '#56d4dd', brightWhite: '#f0f6fc',
      },
      convertEol: false,
      scrollback: 5000,
    })
    term = instance

    fitAddon = new FitAddon()
    instance.loadAddon(fitAddon)
    instance.open(terminalContainerRef.value)
    try { fitAddon.fit() } catch { /* ignore */ }

    instance.onData((data: string) => {
      if (!data) return
      const filtered = data
        .replace(/\x1b\[[?>!][0-9;]*c/g, '')
        .replace(/\x1b\[\??[0-9]+;[0-9]+R/g, '')
        .replace(/\x1b\[[0-9]+n/g, '')
        .replace(/\x1b\](?:10|11);[^\x07\x1b]*(?:\x07|\x1b\\)/g, '')
      if (filtered) {
        sendWs({ type: 'input', data: filtered })
      }
    })

    instance.onResize((size: { cols: number; rows: number }) => {
      sendWs({ type: 'resize', cols: size.cols, rows: size.rows })
    })

    instance.attachCustomKeyEventHandler((e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'c') {
        if (instance.hasSelection()) {
          if (e.type === 'keydown') copyToClipboard(instance.getSelection())
          return false
        }
        return true
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'v') return false
      if (e.key === 'Escape' && isFullscreen.value) {
        if (e.type === 'keydown') toggleFullscreen()
        return false
      }
      return true
    })

    if (screenRef.value) {
      onContextMenuHandler = (e: MouseEvent) => {
        e.preventDefault()
        if (term && term.hasSelection()) {
          copyToClipboard(term.getSelection())
          term.clearSelection()
        } else if (navigator.clipboard?.readText) {
          navigator.clipboard.readText().then((text) => {
            if (text) sendWs({ type: 'input', data: text })
          }).catch(() => toast.info('Clipboard read blocked by browser: press Ctrl+V to paste'))
        } else {
          toast.info('Right-click paste requires HTTPS: press Ctrl+V to paste')
        }
        term?.focus()
      }
      onClickHandler = () => {
        term?.focus()
      }
      screenRef.value.addEventListener('contextmenu', onContextMenuHandler)
      screenRef.value.addEventListener('click', onClickHandler)
    }

    connectWs()

    if (window.ResizeObserver && screenRef.value) {
      resizeObserver = new ResizeObserver(() => {
        if (fitAddon) {
          try { fitAddon.fit() } catch { /* ignore */ }
        }
      })
      resizeObserver.observe(screenRef.value)
    }
  }

  function closeSession(): void {
    sendWs({ type: 'close' })
  }

  onMounted(() => nextTick(() => initTerminal()))

  onUnmounted(() => {
    document.body.style.overflow = ''
    cleanupResizeListeners()
    if (fullscreenTimer) {
      clearTimeout(fullscreenTimer)
      fullscreenTimer = null
    }
    if (screenRef.value) {
      if (onContextMenuHandler) screenRef.value.removeEventListener('contextmenu', onContextMenuHandler)
      if (onClickHandler) screenRef.value.removeEventListener('click', onClickHandler)
    }
    if (resizeObserver) resizeObserver.disconnect()
    if (ws) {
      ws.onopen = null
      ws.onmessage = null
      ws.onerror = null
      ws.onclose = null
      try { ws.close() } catch { /* ignore */ }
      ws = null
    }
    if (term) {
      try { term.dispose() } catch { /* ignore */ }
      term = null
    }
  })

  return {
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
  }
}
