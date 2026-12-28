import { computed, ref, watch } from 'vue'
import { buildAssetSearchHaystack, matchesAssetStatus, matchesGroupFilter } from './filterHelpers'
import { parseUtcDate } from './formatters'

/**
 * Manages AssetTableView filtering, sorting, and pagination state.
 */
export function useAssetTableFilters(props) {
  const groupFilter = ref('')
  const envFilter = ref('')
  const searchQuery = ref('')
  const statusFilter = ref('all')
  const sortCol = ref('id')
  const sortAsc = ref(true)
  const pageSize = ref(10)
  const currentPage = ref(1)

  function resetAssetFilters() {
    groupFilter.value = ''
    envFilter.value = ''
    statusFilter.value = 'all'
    searchQuery.value = ''
  }

  function setSort(col) {
    if (sortCol.value === col) sortAsc.value = !sortAsc.value
    else { sortCol.value = col; sortAsc.value = true }
  }

  const filteredServers = computed(() => {
    let list = props.servers || []
    if (groupFilter.value) list = list.filter(s => matchesGroupFilter(s.group_name, groupFilter.value))
    if (statusFilter.value && statusFilter.value !== 'all') list = list.filter(s => matchesAssetStatus(s, statusFilter.value))
    if (envFilter.value) list = list.filter(s => (s.environment || 'production_core') === envFilter.value)
    if (!searchQuery.value.trim()) return list
    const q = searchQuery.value.toLowerCase().trim()
    return list.filter(s => buildAssetSearchHaystack(s).includes(q))
  })

  const sortedServers = computed(() => {
    const list = [...filteredServers.value]
    if (!sortCol.value || sortCol.value === 'id') return list
    return list.sort((a, b) => {
      let aVal = sortCol.value === 'uptime' ? (a.uptime_secs || 0) : (sortCol.value === 'last_seen' ? (parseUtcDate(a.last_seen).getTime() || 0) : a[sortCol.value])
      let bVal = sortCol.value === 'uptime' ? (b.uptime_secs || 0) : (sortCol.value === 'last_seen' ? (parseUtcDate(b.last_seen).getTime() || 0) : b[sortCol.value])
      if (sortCol.value === 'hostname' || typeof aVal === 'string' || typeof bVal === 'string') {
        aVal = String(aVal ?? '').toLowerCase()
        bVal = String(bVal ?? '').toLowerCase()
      } else {
        aVal = Number.isFinite(Number(aVal)) ? Number(aVal) : 0
        bVal = Number.isFinite(Number(bVal)) ? Number(bVal) : 0
      }
      if (aVal < bVal) return sortAsc.value ? -1 : 1
      if (aVal > bVal) return sortAsc.value ? 1 : -1
      return 0
    })
  })

  const paginatedServers = computed(() => {
    if (pageSize.value === 'all') return sortedServers.value
    const limit = parseInt(pageSize.value, 10) || 10
    return sortedServers.value.slice((currentPage.value - 1) * limit, currentPage.value * limit)
  })

  watch([groupFilter, envFilter, searchQuery, statusFilter], () => { currentPage.value = 1 })

  return {
    groupFilter, envFilter, searchQuery, statusFilter,
    sortCol, sortAsc, pageSize, currentPage,
    resetAssetFilters, setSort, filteredServers, sortedServers, paginatedServers,
  }
}
