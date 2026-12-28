import { ref, onMounted, onUnmounted, type CSSProperties } from 'vue'

export function useFloatingDropdown<T extends { id: string | number } = { id: string | number }>(
  menuHeight = 160,
  widthPx = 176,
  zIndex = 9999,
) {
  const openId = ref<string | number | null>(null)
  const activeItem = ref<T | null>(null)
  const dropdownStyle = ref<CSSProperties>({})

  function close() {
    openId.value = null
    activeItem.value = null
  }

  function toggle(item: T, event?: MouseEvent) {
    if (!item) return
    if (openId.value === item.id) {
      close()
      return
    }
    openId.value = item.id
    activeItem.value = item
    const target = event?.currentTarget as HTMLElement | null
    if (target) {
      const rect = target.getBoundingClientRect()
      const vh = window.innerHeight
      const vw = window.innerWidth
      const spaceBelow = vh - rect.bottom
      const isDropup = spaceBelow < menuHeight + 10 && rect.top > spaceBelow
      const rightOffset = Math.max(8, vw - rect.right)
      dropdownStyle.value = isDropup
        ? { position: 'fixed', bottom: `${Math.max(8, vh - rect.top + 4)}px`, right: `${rightOffset}px`, width: `${widthPx}px`, zIndex }
        : { position: 'fixed', top: `${Math.max(8, rect.bottom + 4)}px`, right: `${rightOffset}px`, width: `${widthPx}px`, zIndex }
    }
  }

  onMounted(() => {
    window.addEventListener('click', close)
    window.addEventListener('scroll', close, true)
    window.addEventListener('resize', close)
  })

  onUnmounted(() => {
    window.removeEventListener('click', close)
    window.removeEventListener('scroll', close, true)
    window.removeEventListener('resize', close)
  })

  return { openId, activeItem, dropdownStyle, toggle, close }
}
