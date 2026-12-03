// Universal Selectable Tooltip Engine
export function initTooltipEngine() {
  if (typeof document === 'undefined') return

  let tipEl = document.getElementById('pantau-copy-tooltip')
  if (!tipEl) {
    tipEl = document.createElement('div')
    tipEl.id = 'pantau-copy-tooltip'
    tipEl.className = 'pantau-copy-tooltip'
    tipEl.setAttribute('role', 'tooltip')
    tipEl.setAttribute('aria-hidden', 'true')
    const tipText = document.createElement('div')
    tipText.id = 'pantau-tip-text'
    tipText.className = 'pantau-tip-text'
    tipEl.appendChild(tipText)
    document.body.appendChild(tipEl)
  }
  const tipTextEl = document.getElementById('pantau-tip-text')

  let currentTarget = null
  let pendingTarget = null
  let savedTitle = null
  let showTimer = null
  let hideTimer = null
  let cleanupTimer = null
  let isHoveringTip = false

  const targetObserver = new MutationObserver(() => {
    if (!currentTarget) return
    if (!document.body.contains(currentTarget)) {
      hide(0)
      return
    }
    if (currentTarget.hasAttribute('title')) {
      const next = (currentTarget.getAttribute('title') || '').trim()
      currentTarget.removeAttribute('title')
      if (next) {
        savedTitle = next
        tipTextEl.textContent = next
        positionTooltip(currentTarget)
      } else {
        savedTitle = null
        hide(0)
      }
      return
    }
    if (currentTarget.hasAttribute('data-tooltip')) {
      const next = (currentTarget.getAttribute('data-tooltip') || '').trim()
      if (next) {
        tipTextEl.textContent = next
        positionTooltip(currentTarget)
      } else {
        hide(0)
      }
    }
  })

  function restoreTitle(target) {
    if (!target || !savedTitle) return
    if (!target.hasAttribute('title')) {
      target.setAttribute('title', savedTitle)
    }
    savedTitle = null
  }

  function detachTarget() {
    targetObserver.disconnect()
    if (currentTarget) {
      currentTarget.removeAttribute('aria-describedby')
      restoreTitle(currentTarget)
      currentTarget = null
    }
  }

  function resolveTooltipTarget(el) {
    if (!el || el === document.body || el === document.documentElement) return null
    if (tipEl.contains(el)) return null

    const attrTitle = el.hasAttribute('title') ? (el.getAttribute('title') || '').trim() : ''
    if (attrTitle) return { target: el, text: attrTitle, fromTitle: true }

    const dataTip = el.hasAttribute('data-tooltip') ? (el.getAttribute('data-tooltip') || '').trim() : ''
    if (dataTip) return { target: el, text: dataTip, fromTitle: false }

    if (el === currentTarget && savedTitle) {
      return { target: el, text: savedTitle, fromTitle: true }
    }

    return resolveTooltipTarget(el.parentElement)
  }

  function positionTooltip(target) {
    if (!target || !document.body.contains(target)) return
    const rect = target.getBoundingClientRect()

    tipEl.style.visibility = 'hidden'
    tipEl.style.display = 'block'
    const tipRect = tipEl.getBoundingClientRect()

    const margin = 8
    const gap = 8
    let placement = 'top'
    let top = rect.top - tipRect.height - gap

    if (top < margin) {
      placement = 'bottom'
      top = rect.bottom + gap
    }

    const maxTop = Math.max(margin, window.innerHeight - tipRect.height - margin)
    top = Math.min(Math.max(margin, top), maxTop)

    const targetCenterX = rect.left + rect.width / 2
    const maxLeft = Math.max(margin, window.innerWidth - tipRect.width - margin)
    const left = Math.min(Math.max(margin, targetCenterX - tipRect.width / 2), maxLeft)

    const arrowX = Math.min(Math.max(10, targetCenterX - left), Math.max(10, tipRect.width - 10))
    tipEl.dataset.placement = placement
    tipEl.style.setProperty('--tip-arrow-x', `${Math.round(arrowX)}px`)
    tipEl.style.top = `${Math.round(top)}px`
    tipEl.style.left = `${Math.round(left)}px`
    tipEl.style.visibility = 'visible'
  }

  function activateTarget(target, text, fromTitle) {
    if (!target || !document.body.contains(target)) return
    if (currentTarget && currentTarget !== target) {
      detachTarget()
    }
    currentTarget = target
    if (fromTitle && target.hasAttribute('title')) {
      savedTitle = (target.getAttribute('title') || '').trim() || text
      target.removeAttribute('title')
    } else if (!fromTitle) {
      savedTitle = null
    }
    target.setAttribute('aria-describedby', tipEl.id)
    targetObserver.observe(target, { attributes: true, attributeFilter: ['title', 'data-tooltip'] })

    tipTextEl.textContent = text
    positionTooltip(target)
    tipEl.classList.add('show')
    tipEl.setAttribute('aria-hidden', 'false')
  }

  function show(target, text, fromTitle) {
    clearTimeout(hideTimer)
    clearTimeout(showTimer)
    clearTimeout(cleanupTimer)

    const delay = currentTarget ? 45 : 160
    pendingTarget = target

    showTimer = setTimeout(() => {
      if (pendingTarget !== target || !document.body.contains(target)) return
      pendingTarget = null
      activateTarget(target, text, fromTitle)
    }, delay)
  }

  function hide(delay = 160) {
    clearTimeout(showTimer)
    clearTimeout(hideTimer)
    pendingTarget = null

    if (delay === 0) {
      isHoveringTip = false
      tipEl.classList.remove('show')
      tipEl.setAttribute('aria-hidden', 'true')
      tipEl.style.display = 'none'
      tipEl.style.visibility = 'hidden'
      detachTarget()
      return
    }

    hideTimer = setTimeout(() => {
      if (isHoveringTip) return
      tipEl.classList.remove('show')
      tipEl.setAttribute('aria-hidden', 'true')
      detachTarget()
      clearTimeout(cleanupTimer)
      cleanupTimer = setTimeout(() => {
        if (!tipEl.classList.contains('show')) {
          tipEl.style.display = 'none'
          tipEl.style.visibility = 'hidden'
        }
      }, 120)
    }, delay)
  }

  tipEl.addEventListener('mouseenter', () => {
    isHoveringTip = true
    clearTimeout(hideTimer)
    clearTimeout(cleanupTimer)
  })

  tipEl.addEventListener('mouseleave', () => {
    isHoveringTip = false
    hide(140)
  })

  document.addEventListener('mouseover', (e) => {
    if (tipEl.contains(e.target)) return
    const res = resolveTooltipTarget(e.target)
    if (!res) {
      if (pendingTarget) {
        clearTimeout(showTimer)
        pendingTarget = null
      }
      if (currentTarget && !isHoveringTip) hide(160)
      return
    }

    if (currentTarget === res.target) {
      clearTimeout(hideTimer)
      clearTimeout(cleanupTimer)
      return
    }
    if (pendingTarget === res.target) return
    show(res.target, res.text, res.fromTitle)
  }, { passive: true })

  document.addEventListener('mouseout', (e) => {
    const related = e.relatedTarget
    if (related && tipEl.contains(related)) return
    if (pendingTarget && (!related || !pendingTarget.contains(related))) {
      clearTimeout(showTimer)
      pendingTarget = null
    }
    if (!currentTarget) return
    if (related && currentTarget.contains(related)) return
    hide(160)
  }, { passive: true })

  document.addEventListener('focusin', (e) => {
    if (tipEl.contains(e.target)) return
    if (typeof e.target.matches === 'function' && !e.target.matches(':focus-visible')) return
    const res = resolveTooltipTarget(e.target)
    if (!res) return
    show(res.target, res.text, res.fromTitle)
  })

  document.addEventListener('focusout', (e) => {
    if (e.relatedTarget && tipEl.contains(e.relatedTarget)) return
    if (pendingTarget === e.target) {
      clearTimeout(showTimer)
      pendingTarget = null
    }
    if (currentTarget && (currentTarget === e.target || currentTarget.contains(e.target))) {
      hide(0)
    }
  })

  window.addEventListener('scroll', () => {
    if (!isHoveringTip) hide(0)
  }, { passive: true, capture: true })

  window.addEventListener('resize', () => {
    hide(0)
  }, { passive: true })

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') hide(0)
  })

  document.addEventListener('click', (e) => {
    if (tipEl.contains(e.target)) return
    hide(0)
  })
}
