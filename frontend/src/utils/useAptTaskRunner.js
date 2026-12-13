import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { Terminal } from 'xterm'
import { FitAddon } from 'xterm-addon-fit'
import { apiFetch } from './api'

/**
 * Manages APT/package task runner xterm.js viewport, polling, and elapsed timer.
 */
export function useAptTaskRunner({ props, emit }) {
  const termContainerRef = ref(null)
  const status = ref('running')
  const isRunning = computed(() => status.value === 'running')
  const footerNote = ref('Dispatching command to remote agent...')
  const upgradableCount = ref(0)
  const canSuggestFix = ref(false)
  const rebootRequired = ref(false)
  const rebootPkgs = ref([])
  const elapsedSec = ref(0)

  let term = null
  let fitAddon = null
  let pollTimer = null
  let secTimer = null
  let lastRendered = ''

  const modalTitle = computed(() => {
    if (props.taskUnit === 'APT_UPDATE') return 'Update OS Package Index'
    if (props.taskUnit === 'APT_UPGRADE' || props.taskUnit === 'APT_UPGRADE_INTERACT') return 'Upgrade OS Packages'
    if (props.taskUnit === 'APT_FIX') return 'Repair OS Packages (dpkg / apt fix)'
    if (props.taskUnit === 'PKG_UPGRADE') return `Upgrade Package: ${props.taskDetail || ''}`
    if (props.taskUnit === 'PKG_CLEAN') return 'Clean Package Cache'
    return 'OS Package Task'
  })

  const statusLabel = computed(() => {
    if (status.value === 'running') return 'Running'
    if (status.value === 'success') return 'Completed'
    if (status.value === 'warning') return 'Warning'
    return 'Failed'
  })

  const badgeClass = computed(() => {
    if (status.value === 'running') return 'bg-cyan-950/80 text-cyan-300 border-cyan-600/60'
    if (status.value === 'success') return 'bg-emerald-950/80 text-emerald-300 border-emerald-600/60'
    if (status.value === 'warning') return 'bg-amber-950/80 text-amber-300 border-amber-600/60'
    return 'bg-rose-950/80 text-rose-300 border-rose-600/60'
  })

  const elapsedFormatted = computed(() => {
    const m = Math.floor(elapsedSec.value / 60)
    const s = elapsedSec.value % 60
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  })

  function initTerminal() {
    if (term) { term.dispose(); term = null }
    if (!termContainerRef.value) return
    term = new Terminal({
      convertEol: true, disableStdin: true, cursorBlink: false, fontSize: 12,
      fontFamily: "'JetBrains Mono', Menlo, Monaco, Consolas, monospace",
      theme: { background: '#050811', foreground: '#e2e8f0' },
    })
    fitAddon = new FitAddon()
    term.loadAddon(fitAddon)
    term.open(termContainerRef.value)
    fitAddon.fit()
    term.writeln(`\x1b[36m── ${modalTitle.value} (${props.hostname || 'Host'}) ──\x1b[0m\r\n`)
  }

  function writeSnapshot(text) {
    if (!term || !text || text === lastRendered) return
    lastRendered = text
    term.reset()
    term.writeln(`\x1b[36m── ${modalTitle.value} (${props.hostname || 'Host'}) ──\x1b[0m\r\n`)
    term.write(text)
  }

  function stopTimers() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
    if (secTimer) { clearInterval(secTimer); secTimer = null }
  }

  async function pollTask() {
    if (!props.taskId) return
    try {
      const res = await apiFetch(`/api/logs/request/${props.taskId}`)
      const data = await res.json().catch(() => ({}))
      if (!res.ok) return
      if (data.status === 'pending') { footerNote.value = 'Waiting for remote agent to pick up task...'; return }
      if (data.status === 'executing') {
        footerNote.value = 'Streaming live package manager output...'
        if (data.result) writeSnapshot(data.result)
        return
      }

      stopTimers()
      let parsed = null
      if (typeof data.result === 'string' && data.result.trim().startsWith('{')) {
        try { parsed = JSON.parse(data.result) } catch (_) {}
      }
      const finalOut = parsed?.output || (typeof data.result === 'string' ? data.result : '')
      if (finalOut) writeSnapshot(finalOut)

      if (data.status === 'success') {
        upgradableCount.value = Number(parsed?.apt?.upgradable || 0)
        rebootRequired.value = Boolean(parsed?.apt?.reboot_required)
        rebootPkgs.value = Array.isArray(parsed?.apt?.reboot_pkgs) ? parsed.apt.reboot_pkgs : []
        if (parsed?.warning || parsed?.has_fetch_err) {
          status.value = 'warning'
          footerNote.value = parsed.warning || parsed.fetch_err_reason || 'Completed with repository warnings.'
        } else {
          status.value = 'success'
          const isUpgrade = ['APT_UPGRADE', 'APT_UPGRADE_INTERACT', 'APT_DIST_UPGRADE', 'PKG_UPGRADE'].includes(props.taskUnit)
          if (isUpgrade && rebootRequired.value) {
            const pkgList = rebootPkgs.value.length
              ? ` (${rebootPkgs.value.slice(0, 3).join(', ')}${rebootPkgs.value.length > 3 ? ', ...' : ''})`
              : ''
            footerNote.value = `Reboot required to apply updated packages${pkgList}.`
          } else {
            footerNote.value = props.taskUnit === 'APT_UPDATE'
              ? (upgradableCount.value > 0 ? `${upgradableCount.value} package(s) available for upgrade.` : 'All OS packages are up-to-date.')
              : 'OS package operation completed successfully.'
          }
        }
        emit('completed', { ok: true, unit: props.taskUnit, apt: parsed?.apt || null })
      } else {
        status.value = 'failed'
        const low = (finalOut || '').toLowerCase()
        canSuggestFix.value = props.taskUnit !== 'APT_FIX' && (low.includes('dpkg --configure -a') || low.includes('fix-broken') || low.includes('unmet dependencies'))
        const errLine = (finalOut || '').split('\n').map(l => l.trim()).reverse().find(l => /^e:\s+/i.test(l) || /^error:\s+/i.test(l))
        footerNote.value = parsed?.error || (errLine ? errLine.replace(/^e:\s+/i, '') : 'OS package operation failed.')
        emit('completed', { ok: false, unit: props.taskUnit, apt: parsed?.apt || null })
      }
    } catch (err) {
      console.warn('APT task poll error:', err)
    }
  }

  function computeElapsed() {
    if (!props.startedAt) return 0
    const ms = typeof props.startedAt === 'number' ? props.startedAt : Date.parse(String(props.startedAt).endsWith('Z') ? props.startedAt : `${props.startedAt}Z`)
    if (!ms || Number.isNaN(ms)) return 0
    return Math.max(0, Math.floor((Date.now() - ms) / 1000))
  }

  let isStopped = false

  watch(
    () => [props.isOpen, props.taskId],
    ([open, rid]) => {
      isStopped = true
      stopTimers()
      if (open && rid) {
        isStopped = false
        status.value = 'running'
        upgradableCount.value = 0
        canSuggestFix.value = false
        rebootRequired.value = false
        rebootPkgs.value = []
        elapsedSec.value = computeElapsed()
        lastRendered = ''
        footerNote.value = 'Dispatching command to remote agent...'
        nextTick(() => {
          if (isStopped) return
          initTerminal()
          pollTask()
          pollTimer = setInterval(pollTask, 800)
          secTimer = setInterval(() => {
            elapsedSec.value = props.startedAt ? computeElapsed() : (elapsedSec.value + 1)
          }, 1000)
        })
      } else if (!open && term) {
        term.dispose()
        term = null
      }
    },
    { immediate: true }
  )

  watch(() => props.minimized, () => nextTick(() => { if (fitAddon && term) fitAddon.fit() }))

  onUnmounted(() => {
    isStopped = true
    stopTimers()
    if (term) { term.dispose(); term = null }
  })

  return {
    termContainerRef, status, isRunning, footerNote, upgradableCount,
    canSuggestFix, rebootRequired, rebootPkgs, modalTitle, statusLabel, badgeClass, elapsedFormatted,
  }
}
