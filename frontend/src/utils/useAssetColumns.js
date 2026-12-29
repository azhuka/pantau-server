import { ref, computed } from 'vue'

const STORAGE_COLS_KEY = 'pantau_asset_matrix_columns_v2'

const DEFAULT_COLUMNS = [
  { id: 'status', key: 'col_status', locked: true, visible: true },
  { id: 'hostname', key: 'col_server', locked: true, visible: true },
  { id: 'ip', key: 'col_ip', locked: false, visible: true },
  { id: 'platform', key: 'col_platform', locked: false, visible: true },
  { id: 'os', key: 'col_os', locked: false, visible: true },
  { id: 'cpu', key: 'col_cpu', locked: false, visible: true },
  { id: 'memory', key: 'col_memory', locked: false, visible: true },
  { id: 'storage', key: 'col_storage', locked: false, visible: true },
  { id: 'services', key: 'dash_col_services', locked: false, visible: true },
  { id: 'incidents', key: 'dash_col_incidents', locked: false, visible: true },
  { id: 'uptime', key: 'col_uptime', locked: false, visible: true },
  { id: 'last_seen', key: 'col_last_seen', locked: false, visible: true },
  { id: 'actions', key: 'col_actions', locked: true, visible: true }
]

function loadSavedColumnVisibility() {
  try {
    const raw = localStorage.getItem(STORAGE_COLS_KEY)
    if (raw) {
      const savedIds = JSON.parse(raw)
      if (Array.isArray(savedIds)) {
        const idSet = new Set(savedIds)
        return DEFAULT_COLUMNS.map(col => ({ ...col, visible: col.locked ? true : idSet.has(col.id) }))
      }
    }
  } catch (err) {
    console.warn('Failed to load saved column preference:', err)
  }
  return DEFAULT_COLUMNS.map(col => ({ ...col }))
}

export function useAssetColumns(t) {
  const rawColumns = ref(loadSavedColumnVisibility())

  const columnsConfig = computed(() => rawColumns.value.map(col => ({ ...col, label: t(col.key) || col.id })))
  const visibleColumnsCount = computed(() => rawColumns.value.filter(c => c.visible).length || 1)

  function saveColumnsPreference() {
    try {
      localStorage.setItem(STORAGE_COLS_KEY, JSON.stringify(rawColumns.value.filter(c => c.visible).map(c => c.id)))
    } catch (err) {
      console.warn('Failed to save column preference:', err)
    }
  }

  function isColVisible(colId) {
    const col = rawColumns.value.find(c => c.id === colId)
    return col ? col.visible : true
  }

  function toggleColumn(colId, visible) {
    const target = rawColumns.value.find(c => c.id === colId)
    if (target && !target.locked) {
      target.visible = visible
      saveColumnsPreference()
    }
  }

  function applyColumnPreset(presetName) {
    if (presetName === 'all') {
      rawColumns.value.forEach(col => { col.visible = true })
    } else if (presetName === 'perf') {
      const perfCols = new Set(['status', 'hostname', 'cpu', 'memory', 'storage', 'services', 'incidents', 'uptime', 'last_seen', 'actions'])
      rawColumns.value.forEach(col => { col.visible = col.locked || perfCols.has(col.id) })
    } else if (presetName === 'inventory') {
      const invCols = new Set(['status', 'hostname', 'ip', 'platform', 'os', 'agent', 'uptime', 'actions'])
      rawColumns.value.forEach(col => { col.visible = col.locked || invCols.has(col.id) })
    }
    saveColumnsPreference()
  }

  function resetColumns() {
    rawColumns.value = DEFAULT_COLUMNS.map(col => ({ ...col }))
    saveColumnsPreference()
  }

  return { columnsConfig, visibleColumnsCount, isColVisible, toggleColumn, applyColumnPreset, resetColumns }
}

export function computeDropdownStyle(target) {
  if (!target) return {}
  const rect = target.getBoundingClientRect()
  const vh = window.innerHeight
  const isDropup = (vh - rect.bottom < 230) && (rect.top > vh - rect.bottom)
  const rightOffset = Math.max(8, window.innerWidth - rect.right)
  return isDropup
    ? { position: 'fixed', bottom: `${Math.max(8, vh - rect.top + 4)}px`, right: `${rightOffset}px`, zIndex: 100005, width: '192px' }
    : { position: 'fixed', top: `${Math.max(8, rect.bottom + 4)}px`, right: `${rightOffset}px`, zIndex: 100005, width: '192px' }
}

