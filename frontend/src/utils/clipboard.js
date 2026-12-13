/**
 * Copy text to clipboard using Clipboard API with textarea execCommand fallback for non-HTTPS origins.
 */
export async function copyToClipboard(text) {
  const val = String(text ?? '')
  if (!val) return false

  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(val)
      return true
    } catch (_) {}
  }

  const prevFocus = document.activeElement
  const container = prevFocus?.closest?.('dialog') || document.body
  const ta = document.createElement('textarea')
  ta.value = val
  ta.setAttribute('readonly', '')
  ta.style.position = 'fixed'
  ta.style.top = '0'
  ta.style.left = '0'
  ta.style.opacity = '0'
  container.appendChild(ta)
  ta.focus({ preventScroll: true })
  ta.select()
  ta.setSelectionRange(0, val.length)
  let ok = false
  try {
    ok = document.execCommand('copy')
  } catch (_) {}
  container.removeChild(ta)
  if (prevFocus && typeof prevFocus.focus === 'function') {
    try { prevFocus.focus({ preventScroll: true }) } catch (_) {}
  }
  return ok
}
