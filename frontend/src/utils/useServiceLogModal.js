import { ref, computed, watch, nextTick, onUnmounted } from 'vue'

/**
 * Manages contextual service log polling, live tailing, source discovery, and filtering.
 */
export function useServiceLogModal({ props, emit }) {
  const viewportRef = ref(null)
  const selectedSource = ref('')
  const lineLimit = ref(200)
  const levelFilter = ref('all')
  const search = ref('')
  const rawLogText = ref('')
  const fetching = ref(false)
  const pollStatus = ref('')
  const liveTail = ref(true)
  const userScrolledUp = ref(false)
  const copied = ref(false)

  let pollCancelled = false
  let tailTimer = null

  const cleanUnit = computed(() => String(props.target?.unit || '').replace(/\.service$/, '').trim())
  const cleanProc = computed(() => String(props.target?.processName || '').replace(/\.service$/, '').trim())

  const displayTitle = computed(() => {
    if (!cleanUnit.value) return ''
    if (cleanProc.value && cleanProc.value !== cleanUnit.value) return `${cleanUnit.value}.service (${cleanProc.value})`
    return `${cleanUnit.value}.service`
  })

  const statusBadgeClass = computed(() => {
    const s = String(props.target?.status || '').toLowerCase()
    if (s === 'running' || s === 'up' || s === 'active') return 'bg-emerald-950 text-emerald-300 border border-emerald-800'
    if (s === 'failed' || s === 'down') return 'bg-rose-950 text-rose-300 border border-rose-800'
    return 'bg-gray-800 text-gray-300 border border-gray-700'
  })

  const contextualSources = computed(() => {
    if (!cleanUnit.value) return []
    const sources = []
    const seen = new Set()

    sources.push({ id: cleanUnit.value, label: `Systemd Journal (${cleanUnit.value})`, desc: `journalctl -u ${cleanUnit.value}` })
    seen.add(cleanUnit.value.toUpperCase())

    if (cleanProc.value && cleanProc.value !== cleanUnit.value && !seen.has(cleanProc.value.toUpperCase())) {
      sources.push({ id: cleanProc.value, label: `Process Journal (${cleanProc.value})`, desc: `journalctl _COMM=${cleanProc.value}` })
      seen.add(cleanProc.value.toUpperCase())
    }

    const tokens = new Set()
    for (const raw of [cleanUnit.value.toLowerCase(), cleanProc.value.toLowerCase()]) {
      if (!raw) continue
      tokens.add(raw)
      if (raw.endsWith('d') && raw.length > 3) tokens.add(raw.slice(0, -1))
      raw.split(/[-_]/).forEach(p => { if (p.length > 2) tokens.add(p) })
    }
    if (tokens.has('mysql') || tokens.has('mariadb')) { tokens.add('mysql'); tokens.add('mariadb') }
    if (tokens.has('apache') || tokens.has('apache2') || tokens.has('httpd')) { tokens.add('apache'); tokens.add('apache2'); tokens.add('httpd') }
    if (tokens.has('ssh') || tokens.has('sshd')) { tokens.add('auth'); tokens.add('ssh'); tokens.add('sshd') }

    for (const src of props.availableLogs || []) {
      const sid = String(src.id || '')
      if (!sid || seen.has(sid.toUpperCase())) continue
      const hay = `${sid} ${src.name || ''} ${src.desc || src.path || ''} ${src.group || ''}`.toLowerCase()
      if ([...tokens].some(tk => hay.includes(tk))) {
        sources.push({ id: sid, label: src.name || sid, desc: src.desc || src.path || sid })
        seen.add(sid.toUpperCase())
      }
    }
    return sources
  })

  const activeSourceDesc = computed(() => {
    const found = contextualSources.value.find(s => s.id === selectedSource.value)
    return found?.desc || selectedSource.value || '-'
  })

  function stopTailTimer() {
    if (tailTimer) { clearTimeout(tailTimer); tailTimer = null }
  }

  function scheduleNextTail() {
    stopTailTimer()
    if (!props.target || !liveTail.value || !props.serverOnline) return
    tailTimer = setTimeout(() => {
      if (props.target && liveTail.value && !document.hidden) fetchLogs(true)
    }, 4000)
  }

  watch(() => props.target, (val) => {
    pollCancelled = true
    stopTailTimer()
    rawLogText.value = ''
    pollStatus.value = ''
    levelFilter.value = 'all'
    search.value = ''
    userScrolledUp.value = false
    liveTail.value = true
    if (val && cleanUnit.value) {
      selectedSource.value = cleanUnit.value
      fetchLogs(false)
    }
  })

  function selectSource(srcId) {
    selectedSource.value = srcId
    rawLogText.value = ''
    fetchLogs(false)
  }

  function toggleLiveTail() {
    liveTail.value = !liveTail.value
    if (liveTail.value) {
      userScrolledUp.value = false
      fetchLogs(true)
    } else {
      stopTailTimer()
    }
  }

  function handleScroll() {
    const el = viewportRef.value
    if (!el) return
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 28
    if (!atBottom && liveTail.value) {
      userScrolledUp.value = true
      liveTail.value = false
      stopTailTimer()
    } else if (atBottom) {
      userScrolledUp.value = false
    }
  }

  async function jumpToLatest() {
    userScrolledUp.value = false
    liveTail.value = true
    await nextTick()
    if (viewportRef.value) viewportRef.value.scrollTop = viewportRef.value.scrollHeight
    scheduleNextTail()
  }

  const rawLines = computed(() => {
    if (!rawLogText.value) return []
    return rawLogText.value.split('\n').filter((l, i, arr) => !(i === arr.length - 1 && l === ''))
  })

  const filteredLines = computed(() => {
    const q = search.value.toLowerCase().trim()
    const lvl = levelFilter.value
    const out = []
    rawLines.value.forEach((line, idx) => {
      const low = line.toLowerCase()
      if (lvl === 'err' && !(low.includes('err') || low.includes('crit') || low.includes('emerg') || low.includes('fatal') || low.includes('panic') || /\b5\d\d\b/.test(line))) return
      if (lvl === 'warn' && !(low.includes('warn') || /\b4\d\d\b/.test(line))) return
      if (lvl === 'http_err' && !/\b(4\d\d|5\d\d)\b/.test(line)) return
      if (lvl === 'info' && !(low.includes('info') || low.includes('notice') || /\b(200|201|204)\b/.test(line))) return
      if (q && !low.includes(q)) return
      out.push({ num: idx + 1, text: line })
    })
    return out
  })

  function lineColorClass(line) {
    const l = line.toLowerCase()
    if (l.includes('err') || l.includes('crit') || l.includes('fatal') || l.includes('panic')) return 'text-rose-300'
    if (l.includes('warn')) return 'text-amber-300'
    return 'text-gray-300'
  }

  async function fetchLogs(isTail) {
    if (!props.serverId || !props.serverOnline || !selectedSource.value) return
    if (fetching.value && isTail) return
    pollCancelled = true
    stopTailTimer()
    await new Promise(r => setTimeout(r, 20))
    pollCancelled = false
    fetching.value = true
    pollStatus.value = isTail ? 'Tail polling...' : 'Requesting logs...'
    const token = localStorage.getItem('pantau_token')
    const headers = { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }
    try {
      const res = await fetch('/api/logs/request', {
        method: 'POST',
        headers,
        body: JSON.stringify({ server_id: props.serverId, unit: selectedSource.value, lines: lineLimit.value }),
      })
      const data = await res.json()
      if (!res.ok || !data.id) { pollStatus.value = data.detail || 'Request failed'; return }
      const deadline = Date.now() + 25000
      while (!pollCancelled && Date.now() < deadline) {
        await new Promise(r => setTimeout(r, 1000))
        if (pollCancelled) break
        const pRes = await fetch(`/api/logs/request/${data.id}`, { headers: { Authorization: `Bearer ${token}` } })
        const pData = await pRes.json()
        if (pData.status === 'success') {
          rawLogText.value = pData.result || ''
          pollStatus.value = ''
          if (!userScrolledUp.value) {
            await nextTick()
            if (viewportRef.value) viewportRef.value.scrollTop = viewportRef.value.scrollHeight
          }
          break
        }
        if (pData.status === 'failed') { pollStatus.value = pData.result || 'Agent failed to read logs'; break }
        pollStatus.value = pData.status === 'executing' ? 'Reading journal...' : 'Queued...'
      }
    } catch (e) {
      pollStatus.value = 'Network error'
    } finally {
      fetching.value = false
      scheduleNextTail()
    }
  }

  async function copyLogs() {
    const txt = filteredLines.value.map(x => x.text).join('\n')
    if (!txt) return
    try {
      await navigator.clipboard.writeText(txt)
      copied.value = true
      setTimeout(() => { copied.value = false }, 2000)
    } catch (e) {
      console.error('Clipboard copy failed:', e)
    }
  }

  function downloadLogs() {
    const blob = new Blob([filteredLines.value.map(x => x.text).join('\n')], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `server-${props.serverId}-${selectedSource.value}.log`
    a.click()
    URL.revokeObjectURL(url)
  }

  function openInFullTab() {
    const src = selectedSource.value || cleanUnit.value
    stopTailTimer()
    pollCancelled = true
    emit('open-full-tab', src)
  }

  onUnmounted(() => {
    pollCancelled = true
    stopTailTimer()
  })

  return {
    viewportRef, selectedSource, lineLimit, levelFilter, search,
    fetching, pollStatus, liveTail, userScrolledUp, copied,
    displayTitle, statusBadgeClass, contextualSources, activeSourceDesc,
    rawLines, filteredLines,
    selectSource, toggleLiveTail, handleScroll, jumpToLatest,
    lineColorClass, fetchLogs, copyLogs, downloadLogs, openInFullTab,
  }
}
