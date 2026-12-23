import { onUnmounted, ref, watch } from 'vue'

export interface MinimizedModalEntry {
  id: string
  title: string
  subtitle?: string
  restore: () => void
  close: () => void
}

export const minimizedModals = ref<MinimizedModalEntry[]>([])

let nextUid = 0

function upsertEntry(entry: MinimizedModalEntry) {
  const idx = minimizedModals.value.findIndex((m) => m.id === entry.id)
  if (idx >= 0) {
    minimizedModals.value[idx] = entry
  } else {
    minimizedModals.value.push(entry)
  }
}

function removeEntry(id: string) {
  minimizedModals.value = minimizedModals.value.filter((m) => m.id !== id)
}

export function useModalMinimize(options: {
  id: string
  isOpen: () => boolean
  title: () => string
  subtitle?: () => string
  onClose: () => void
}) {
  const uid = `${options.id}-${++nextUid}`
  const isMinimized = ref(false)

  const syncTray = () => {
    if (options.isOpen() && isMinimized.value) {
      upsertEntry({
        id: uid,
        title: options.title(),
        subtitle: options.subtitle ? options.subtitle() : undefined,
        restore: () => {
          isMinimized.value = false
        },
        close: () => {
          isMinimized.value = false
          options.onClose()
        },
      })
    } else {
      removeEntry(uid)
    }
  }

  watch(options.isOpen, (open) => {
    if (!open) isMinimized.value = false
    syncTray()
  }, { immediate: true })

  watch(isMinimized, syncTray)
  watch(options.title, syncTray)
  if (options.subtitle) watch(options.subtitle, syncTray)

  onUnmounted(() => {
    removeEntry(uid)
  })

  return {
    isMinimized,
    minimize: () => {
      isMinimized.value = true
    },
    restore: () => {
      isMinimized.value = false
    },
  }
}
