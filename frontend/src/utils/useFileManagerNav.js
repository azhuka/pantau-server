import { ref, computed, onMounted, onUnmounted } from 'vue'

/**
 * Manages remote file manager navigation, directory listing, selection, and dropdown positioning.
 */
export function useFileManagerNav({ props, emit, onOpenEditor }) {
  const currentPath = ref('/root')
  const loading = ref(false)
  const items = ref([])
  const searchFilter = ref('')
  const historyStack = ref([])
  const historyIndex = ref(-1)
  const selectedPaths = ref([])
  const isManualPathInput = ref(false)
  const manualPathInputValue = ref('')
  const feedbackMsg = ref(null)
  const activeDropdownPath = ref(null)
  const dropdownPositionStyle = ref({})
  const bookmarks = ref([])

  const breadcrumbSegments = computed(() => {
    if (!currentPath.value || currentPath.value === '/') return []
    const parts = currentPath.value.split('/').filter(Boolean)
    let accum = ''
    return parts.map(p => {
      accum += '/' + p
      return { name: p, path: accum }
    })
  })

  const filteredItems = computed(() => {
    const list = items.value.filter(i => i.name !== '.. (parent)' && i.name !== '..')
    if (!searchFilter.value) return list
    const q = searchFilter.value.toLowerCase()
    return list.filter(i => i.name.toLowerCase().includes(q))
  })

  const isAllSelected = computed(() => {
    if (filteredItems.value.length === 0) return false
    return filteredItems.value.every(i => selectedPaths.value.includes(i.path))
  })

  const summaryStats = computed(() => {
    const dirs = filteredItems.value.filter(i => i.is_dir).length
    const files = filteredItems.value.filter(i => !i.is_dir).length
    return `${filteredItems.value.length} items (${dirs} folders, ${files} files)`
  })

  function notify(text, type = 'success') {
    feedbackMsg.value = { text, type }
    setTimeout(() => {
      if (feedbackMsg.value?.text === text) feedbackMsg.value = null
    }, 3500)
  }

  function copyIp(ip) {
    if (!ip) return
    navigator.clipboard.writeText(ip).then(() => notify(`IP ${ip} copied to clipboard!`))
  }

  const isSelected = (path) => selectedPaths.value.includes(path)

  function toggleSelect(path) {
    const idx = selectedPaths.value.indexOf(path)
    if (idx >= 0) selectedPaths.value.splice(idx, 1)
    else selectedPaths.value.push(path)
  }

  function toggleSelectAll() {
    selectedPaths.value = isAllSelected.value ? [] : filteredItems.value.map(i => i.path)
  }

  function clearSelection() {
    selectedPaths.value = []
  }

  function closeDropdown() {
    activeDropdownPath.value = null
  }

  function toggleDropdown(path, event) {
    if (activeDropdownPath.value === path) {
      closeDropdown()
      return
    }
    activeDropdownPath.value = path
    if (event?.currentTarget) {
      const rect = event.currentTarget.getBoundingClientRect()
      const spaceBelow = window.innerHeight - rect.bottom
      const spaceAbove = rect.top
      const right = `${Math.max(8, window.innerWidth - rect.right)}px`
      if (spaceBelow < 310 && spaceAbove > spaceBelow) {
        dropdownPositionStyle.value = {
          bottom: `${window.innerHeight - rect.top + 4}px`,
          right,
          maxHeight: `${Math.min(420, spaceAbove - 16)}px`
        }
      } else {
        dropdownPositionStyle.value = {
          top: `${rect.bottom + 4}px`,
          right,
          maxHeight: `${Math.min(420, spaceBelow - 16)}px`
        }
      }
    }
  }

  function handleClickOutside(e) {
    if (activeDropdownPath.value && !e.target.closest('.noc-act-dropdown') && !e.target.closest('.noc-act-dropdown-menu')) {
      closeDropdown()
    }
  }

  onMounted(() => {
    window.addEventListener('click', handleClickOutside)
    window.addEventListener('scroll', closeDropdown, true)
    window.addEventListener('resize', closeDropdown)
  })

  onUnmounted(() => {
    window.removeEventListener('click', handleClickOutside)
    window.removeEventListener('scroll', closeDropdown, true)
    window.removeEventListener('resize', closeDropdown)
  })

  async function loadDirectory(path = currentPath.value, pushToHistory = true) {
    if (!props.server?.id) return
    loading.value = true
    closeDropdown()
    selectedPaths.value = []
    const token = localStorage.getItem('pantau_token')
    try {
      const res = await fetch(`/api/servers/${props.server.id}/files?path=${encodeURIComponent(path)}`, {
        headers: { Authorization: `Bearer ${token}` }
      })
      const data = await res.json()
      if (data.ok) {
        currentPath.value = data.path
        items.value = data.items || []
        isManualPathInput.value = false
        if (Array.isArray(data.bookmarks)) bookmarks.value = data.bookmarks
        if (pushToHistory) {
          if (historyIndex.value < historyStack.value.length - 1) {
            historyStack.value = historyStack.value.slice(0, historyIndex.value + 1)
          }
          historyStack.value.push(data.path)
          historyIndex.value = historyStack.value.length - 1
        }
      } else {
        notify(data.detail || 'Failed to list directory', 'error')
      }
    } catch (err) {
      notify('Network error: ' + err.message, 'error')
    } finally {
      loading.value = false
    }
  }

  function goBack() {
    if (historyIndex.value > 0) {
      historyIndex.value--
      loadDirectory(historyStack.value[historyIndex.value], false)
    }
  }

  function goForward() {
    if (historyIndex.value < historyStack.value.length - 1) {
      historyIndex.value++
      loadDirectory(historyStack.value[historyIndex.value], false)
    }
  }

  function navigateUp() {
    if (currentPath.value === '/' || !currentPath.value) return
    const parts = currentPath.value.split('/').filter(Boolean)
    parts.pop()
    loadDirectory('/' + parts.join('/'))
  }

  const refreshCurrent = () => loadDirectory(currentPath.value, false)

  function toggleManualPathInput() {
    isManualPathInput.value = !isManualPathInput.value
    if (isManualPathInput.value) manualPathInputValue.value = currentPath.value
  }

  function submitManualPath() {
    const path = manualPathInputValue.value.trim()
    if (path) loadDirectory(path)
  }

  function emitTerminalAtPath() {
    notify(`Launching Web Terminal at ${currentPath.value}...`, 'success')
    emit('open-terminal', { ...props.server, workingDirectory: currentPath.value })
  }

  function openTerminalAtFolder(item) {
    notify(`Launching Web Terminal at ${item.path}...`, 'success')
    emit('open-terminal', { ...props.server, workingDirectory: item.path })
  }

  function popoutWindow() {
    window.open(
      `/?standalone=files&sid=${props.server.id}`,
      `pantau_fm_${props.server.id}`,
      'popup=yes,width=1220,height=820,menubar=no,toolbar=no,status=no'
    )
  }

  function handleItemClick(item) {
    if (item.is_dir) loadDirectory(item.path)
    else onOpenEditor(item)
  }

  async function lockFileManager() {
    const token = localStorage.getItem('pantau_token')
    try {
      const res = await fetch(`/api/servers/${props.server.id}/files/lock`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` }
      })
      if (!res.ok) console.warn('Failed to lock file manager session:', res.status)
    } catch (err) {
      console.warn('Failed to lock file manager session:', err)
    }
    emit('close')
  }

  return {
    currentPath, loading, items, searchFilter, historyStack, historyIndex,
    selectedPaths, isManualPathInput, manualPathInputValue, feedbackMsg,
    activeDropdownPath, dropdownPositionStyle, bookmarks,
    breadcrumbSegments, filteredItems, isAllSelected, summaryStats,
    notify, copyIp, isSelected, toggleSelect, toggleSelectAll, clearSelection,
    closeDropdown, toggleDropdown, loadDirectory, goBack, goForward, navigateUp,
    refreshCurrent, toggleManualPathInput, submitManualPath,
    emitTerminalAtPath, openTerminalAtFolder, popoutWindow, handleItemClick, lockFileManager,
  }
}
