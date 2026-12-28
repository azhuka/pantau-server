<template>
  <NocFilterPanel
    :has-active-filters="hasActiveFilters"
    :summary-text="summaryLabel"
    @reset="$emit('reset')"
  >
    <template #fields>
      <!-- Operator / user filter -->
      <div class="noc-filter-col">
        <label class="noc-filter-label">{{ t('flt_operator') }}</label>
        <NocSelect
          :model-value="user"
          :options="userSelectOptions"
          :aria-label="t('flt_operator')"
          size="md"
          @update:model-value="$emit('update:user', $event)"
        />
      </div>

      <!-- Target server / asset filter -->
      <div class="noc-filter-col">
        <label class="noc-filter-label">{{ t('flt_asset') }}</label>
        <NocSelect
          :model-value="serverId"
          :options="serverSelectOptions"
          :aria-label="t('flt_asset')"
          size="md"
          @update:model-value="$emit('update:serverId', $event)"
        />
      </div>

      <!-- Action category & specific action filter -->
      <div class="noc-filter-col">
        <label class="noc-filter-label">{{ t('flt_action') }}</label>
        <NocSelect
          :model-value="action"
          :options="actionSelectOptions"
          :aria-label="t('flt_action')"
          size="md"
          @update:model-value="$emit('update:action', $event)"
        />
      </div>

      <!-- Status filter -->
      <div class="noc-filter-col">
        <label class="noc-filter-label">{{ t('flt_status') }}</label>
        <NocSelect
          :model-value="status"
          :options="statusSelectOptions"
          :aria-label="t('flt_status')"
          size="md"
          @update:model-value="$emit('update:status', $event)"
        />
      </div>

      <!-- Custom date range -->
      <div class="noc-filter-col">
        <label class="noc-filter-label" for="audit-date-start">{{ t('flt_date_range') }}</label>
        <div class="noc-date-range">
          <svg class="w-3.5 h-3.5 text-noc-muted shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
          </svg>
          <input
            id="audit-date-start"
            type="date"
            :value="startDate"
            @change="onDateChange($event.target.value, endDate)"
            placeholder="YYYY-MM-DD"
            title="Start Date"
            aria-label="Start Date"
          />
          <span class="text-noc-muted">–</span>
          <input
            id="audit-date-end"
            type="date"
            :value="endDate"
            @change="onDateChange(startDate, $event.target.value)"
            placeholder="YYYY-MM-DD"
            title="End Date"
            aria-label="End Date"
          />
        </div>
      </div>

      <!-- Debounced search keyword -->
      <div class="noc-filter-col-search">
        <label class="noc-filter-label" for="audit-search-input">{{ t('flt_search') }}</label>
        <div class="noc-filter-search-box">
          <svg class="w-3.5 h-3.5 text-gray-500 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <input
            id="audit-search-input"
            :value="search"
            @input="$emit('update:search', $event.target.value)"
            type="search"
            placeholder="Search target, command, result..."
          />
        </div>
      </div>
    </template>

    <!-- Row 2: Quick Period Presets + Fetch Limit -->
    <template #sub>
      <span class="text-[10px] font-bold uppercase tracking-wider text-gray-400">{{ t('flt_preset') }}</span>
      <div class="inline-flex items-center gap-1 flex-wrap">
        <button
          v-for="p in presets"
          :key="p.val"
          type="button"
          class="noc-btn-preset"
          :class="{ 'is-on': period === p.val }"
          @click="selectPreset(p.val)"
        >
          {{ p.label }}
        </button>
        <button
          v-if="period === 'custom' || startDate || endDate"
          type="button"
          class="noc-btn-preset is-on"
          @click="selectPreset('custom')"
        >
          {{ t('flt_preset_custom') }}
        </button>
      </div>
      <div class="inline-flex items-center gap-1.5 ml-auto">
        <span class="text-[10px] font-bold uppercase tracking-wider text-gray-400">Limit</span>
        <NocSelect
          :model-value="String(limit)"
          @update:model-value="$emit('update:limit', Number($event))"
          size="sm"
          aria-label="Fetch limit"
          :options="[
            { value: '100', label: '100 rows' },
            { value: '300', label: '300 rows' },
            { value: '500', label: '500 rows' },
          ]"
        />
      </div>
    </template>
  </NocFilterPanel>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from '../../i18n'
import NocFilterPanel from '../common/NocFilterPanel.vue'
import NocSelect from '../common/NocSelect.vue'

const { t } = useI18n()

const props = defineProps({
  users: { type: Array, default: () => [] },
  servers: { type: Array, default: () => [] },
  categories: { type: Array, default: () => [] },
  user: { type: String, default: '' },
  serverId: { type: String, default: '' },
  action: { type: String, default: '' },
  status: { type: String, default: '' },
  period: { type: String, default: '24h' },
  startDate: { type: String, default: '' },
  endDate: { type: String, default: '' },
  search: { type: String, default: '' },
  limit: { type: Number, default: 300 },
  totalRows: { type: Number, default: 0 },
  totalCount: { type: Number, default: 0 },
  truncated: { type: Boolean, default: false },
})

const emit = defineEmits([
  'update:user', 'update:serverId', 'update:action', 'update:status',
  'update:period', 'update:startDate', 'update:endDate', 'update:search', 'update:limit', 'reset'
])

const userSelectOptions = computed(() => [
  { value: '', label: t('flt_all_operators') },
  ...props.users.map(u => ({ value: u, label: u })),
])

const serverSelectOptions = computed(() => [
  { value: '', label: t('flt_all_assets') },
  ...props.servers.map(srv => ({ value: String(srv.id), label: srv.hostname })),
])

const actionSelectOptions = computed(() => {
  const opts = [{ value: '', label: t('flt_all_actions') }]
  for (const cat of props.categories) {
    opts.push({ value: cat.id, label: `All ${cat.name}` })
    for (const act of cat.actions || []) {
      opts.push({ value: act.key, label: `${cat.name}: ${act.label}` })
    }
  }
  return opts
})

const statusSelectOptions = computed(() => [
  { value: '', label: t('audit_status_all') },
  { value: 'SUCCESS', label: t('audit_status_success') },
  { value: 'RESOLVED', label: t('audit_status_resolved') || 'Resolved' },
  { value: 'FAILED', label: t('audit_status_failed') },
  { value: 'EXECUTING', label: t('audit_status_executing') },
  { value: 'PENDING', label: t('audit_status_pending') },
])

const presets = computed(() => [
  { val: 'all', label: t('audit_period_all') },
  { val: 'today', label: t('audit_period_today') },
  { val: '24h', label: t('audit_period_24h') },
  { val: '7d', label: t('audit_period_7d') },
  { val: '30d', label: t('audit_period_30d') },
])

const hasActiveFilters = computed(() => Boolean(
  props.user || props.serverId || props.action || props.status || props.startDate || props.endDate || props.search.trim() || props.period !== '24h'
))

const summaryLabel = computed(() => {
  const countText = props.truncated && props.totalCount > props.totalRows
    ? `Showing ${props.totalRows} of ${props.totalCount}+ entries`
    : props.truncated
      ? `Showing ${props.totalRows}+ entries (limit reached)`
      : `${props.totalRows} entries`
  if (props.startDate || props.endDate) return `${countText} (${props.startDate || '...'} to ${props.endDate || 'now'})`
  return countText
})

function selectPreset(val) {
  if (val !== 'custom') {
    emit('update:startDate', '')
    emit('update:endDate', '')
  }
  emit('update:period', val)
}

function onDateChange(s, e) {
  emit('update:startDate', s)
  emit('update:endDate', e)
  emit('update:period', (s || e) ? 'custom' : '24h')
}
</script>
