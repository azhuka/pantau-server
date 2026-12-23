import { onMounted, onUnmounted } from 'vue'

interface ModalEntry {
  isOpen: () => boolean
  close: () => void
}

const stack: ModalEntry[] = []
let listenerAttached = false

function onKeyDown(e: KeyboardEvent) {
  if (e.key !== 'Escape') return
  for (let i = stack.length - 1; i >= 0; i--) {
    const item = stack[i]
    if (item.isOpen()) {
      e.preventDefault()
      e.stopImmediatePropagation()
      item.close()
      return
    }
  }
}

export function useModalEsc(isOpen: (() => boolean) | boolean, onClose: () => void) {
  const entry: ModalEntry = {
    isOpen: typeof isOpen === 'function' ? isOpen : () => Boolean(isOpen),
    close: onClose,
  }
  onMounted(() => {
    stack.push(entry)
    if (!listenerAttached && typeof window !== 'undefined') {
      window.addEventListener('keydown', onKeyDown, true)
      listenerAttached = true
    }
  })
  onUnmounted(() => {
    const idx = stack.indexOf(entry)
    if (idx !== -1) stack.splice(idx, 1)
  })
}
