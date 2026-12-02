import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { Terminal } from 'xterm'
import { FitAddon } from 'xterm-addon-fit'
import { useI18n } from '../i18n'
import { useToast } from './useToast'

function copyTextToClipboard(text) {
  if (!text) return
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).catch(() => {})
    return
  }
  const ta = document.createElement('textarea')
  ta.value = text
  ta.style.position = 'fixed'
  ta.style.opacity = '0'
  document.body.appendChild(ta)
  ta.select()
  try { document.execCommand('copy') } catch (e) {}
  document.body.removeChild(ta)
}

/**
 * Manages an xterm.js terminal instance, WebSocket PTY bridge, clipboard handling, and resize/fullscreen state.
 */
export function useWorkspaceTerminal(props) {
  const { t } = useI18n()
  const toast = useToast()

  const screenRef = ref(null)
  const terminalContainerRef = ref(null)
  const isFullscreen = ref(false)
  const isConnected = ref(false)
  const isResizing = ref(false)
  const terminalHeight = ref(320)

  let term = null
  let fitAddon = null
  let ws = null
  let resizeObserver = null
  let fullscreenTimer = null
  let onContextMenuHandler = null
  let onClickHandler = null

  function clearScreen() {
    if (!term) return
    term.clear()
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'input', data: '\x15\x0c' }))
    }
    term.focus()
  }

  function toggleFullscreen() {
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

  let activeMoveHandler = null
  let activeUpHandler = null

  function cleanupResizeListeners() {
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

  function startResize(e) {
    cleanupResizeListeners()
    isResizing.value = true
    const startY = e.clientY
    const startH = terminalHeight.value
    document.body.style.userSelect = 'none'
    document.body.style.cursor = 'ns-resize'

    activeMoveHandler = (moveEvent) => {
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

  function connectWs() {
    if (ws) {
      ws.onopen = null
      ws.onmessage = null
      ws.onerror = null
      ws.onclose = null
      try { ws.close() } catch (e) {}
      ws = null
    }
    const proto = (window.location.protocol === 'https:') ? 'wss:' : 'ws:'
    const token = localStorage.getItem('pantau_token') || ''
    const wsUrl = `${proto}//${window.location.host}/ws/servers/${props.server.id}/terminal?token=${encodeURIComponent(token)}`

    term.write(`\x1b[90m[${t('term_connecting')}]\x1b[0m\r\n`)

    try {
      ws = new WebSocket(wsUrl)
    } catch (err) {
      term.write(`\r\n\x1b[31m[WebSocket connection error: ${err.message}]\x1b[0m\r\n`)
      return
    }

    ws.onopen = () => {
      isConnected.value = true
      if (fitAddon) fitAddon.fit()
      if (term) {
        ws.send(JSON.stringify({ type: 'resize', cols: term.cols, rows: term.rows }))
        term.focus()
      }
    }

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data)
        if (msg.type === 'stdout' && msg.data) {
          const sanitized = (typeof msg.data === 'string')
            ? msg.data.replace(/\x1b\[c|\x1b\[0c|\x1b\[>c|\x1b\[>0c|\x1b\[>q/g, '')
            : msg.data
          if (sanitized && term) term.write(sanitized)
        }
      } catch (e) {
        if (term) term.write(event.data)
      }
    }

    ws.onclose = () => {
      isConnected.value = false
      if (term) term.write(`\r\n\x1b[90m[${t('term_session_closed')}]\x1b[0m\r\n`)
    }
  }

  function initTerminal() {
    if (!terminalContainerRef.value || term) return

    term = new Terminal({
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
        brightBlue: '#79c0ff', brightMagenta: '#d2a8ff', brightCyan: '#56d4dd', brightWhite: '#f0f6fc'
      },
      convertEol: false,
      scrollback: 5000
    })

    fitAddon = new FitAddon()
    term.loadAddon(fitAddon)
    term.open(terminalContainerRef.value)
    try { fitAddon.fit() } catch (e) {}

    term.onData(data => {
      if (!data) return
      const filtered = (typeof data === 'string')
        ? data.replace(/\x1b\[[?>!][0-9;]*c/g, '').replace(/\x1b\[\??[0-9]+;[0-9]+R/g, '').replace(/\x1b\[[0-9]+n/g, '').replace(/\x1b\](?:10|11);[^\x07\x1b]*(?:\x07|\x1b\\)/g, '')
        : data
      if (filtered && ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'input', data: filtered }))
      }
    })

    term.onResize(size => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'resize', cols: size.cols, rows: size.rows }))
      }
    })

    term.attachCustomKeyEventHandler(e => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'c') {
        if (term.hasSelection()) {
          if (e.type === 'keydown') copyTextToClipboard(term.getSelection())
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
      onContextMenuHandler = (e) => {
        e.preventDefault()
        if (term && term.hasSelection()) {
          copyTextToClipboard(term.getSelection())
          term.clearSelection()
        } else if (navigator.clipboard?.readText) {
          navigator.clipboard.readText().then(text => {
            if (text && ws && ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({ type: 'input', data: text }))
            }
          }).catch(() => toast.info('Clipboard read blocked by browser — press Ctrl+V to paste'))
        } else {
          toast.info('Right-click paste requires HTTPS — press Ctrl+V to paste')
        }
        if (term) term.focus()
      }
      onClickHandler = () => {
        if (term) term.focus()
      }
      screenRef.value.addEventListener('contextmenu', onContextMenuHandler)
      screenRef.value.addEventListener('click', onClickHandler)
    }

    connectWs()

    if (window.ResizeObserver && screenRef.value) {
      resizeObserver = new ResizeObserver(() => {
        if (fitAddon) {
          try { fitAddon.fit() } catch (e) {}
        }
      })
      resizeObserver.observe(screenRef.value)
    }
  }

  function closeSession() {
    if (ws && ws.readyState === WebSocket.OPEN) {
      try { ws.send(JSON.stringify({ type: 'close' })) } catch (e) {}
    }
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
      try { ws.close() } catch (e) {}
      ws = null
    }
    if (term) {
      try { term.dispose() } catch (e) {}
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
