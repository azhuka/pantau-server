<template>
  <NocFilterPanel
    class="relative z-30"
    :has-active-filters="hasActiveFilters"
    :summary-text="`${filteredCount} of ${totalCount} assets`"
    @reset="$emit('reset')"
  >
    <template #fields>
      <!-- 1. Asset Group Filter -->
      <div class="noc-filter-col">
        <label class="noc-filter-label">{{ t('flt_group') }}</label>
        <NocSelect
          :model-value="group"
          :options="groupSelectOptions"
          :aria-label="t('flt_group')"
          size="md"
          @update:model-value="$emit('update:group', $event)"
        />
      </div>

      <!-- 2. Connectivity & Health Status Filter -->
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

      <!-- 3. Environment Filter -->
      <div class="noc-filter-col">
        <label class="noc-filter-label">{{ t('flt_env') }}</label>
        <NocSelect
          :model-value="environment"
          :options="envSelectOptions"
          :aria-label="t('flt_env')"
          size="md"
          @update:model-value="$emit('update:environment', $event)"
        />
      </div>

      <!-- 4. Comprehensive Search -->
      <div class="noc-filter-col-search">
        <label class="noc-filter-label" for="assets-search-input">{{ t('flt_search') }}</label>
        <div class="noc-filter-search-box">
          <svg class="w-3.5 h-3.5 text-gray-500 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <input
            id="assets-search-input"
            :value="search"
            @input="$emit('update:search', $event.target.value)"
            type="search"
            :placeholder="t('search_placeholder')"
          />
        </div>
      </div>
    </template>

    <template #actions>
      <ColumnCustomizerDropdown
        :columns="columns"
        @toggle="(id, v) => $emit('toggle-col', id, v)"
        @preset="(p) => $emit('preset-col', p)"
        @reset="$emit('reset-col')"
      />
    </template>
  </NocFilterPanel>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from '../../i18n'
import { extractGroupOptions } from '../../utils/filterHelpers'
import NocFilterPanel from '../common/NocFilterPanel.vue'
import NocSelect from '../common/NocSelect.vue'
import ColumnCustomizerDropdown from './ColumnCustomizerDropdown.vue'

const { t } = useI18n()

const props = defineProps({
  servers: { type: Array, default: () => [] },
  group: { type: String, default: '' },
  status: { type: String, default: 'all' },
  environment: { type: String, default: '' },
  search: { type: String, default: '' },
  columns: { type: Array, default: () => [] },
  filteredCount: { type: Number, default: 0 },
  totalCount: { type: Number, default: 0 },
})

defineEmits([
  'update:group', 'update:status', 'update:environment', 'update:search',
  'reset', 'toggle-col', 'preset-col', 'reset-col'
])

const groupMeta = computed(() => extractGroupOptions(props.servers))

const groupSelectOptions = computed(() => {
  const opts = [{ value: '', label: `${t('flt_all_groups')} (${props.totalCount})` }]
  for (const g of groupMeta.value.groups) {
    opts.push({ value: g, label: `${g} (${groupMeta.value.counts[g]})` })
  }
  if (groupMeta.value.ungroupedCount > 0) {
    opts.push({ value: '__none__', label: `${t('flt_ungrouped')} (${groupMeta.value.ungroupedCount})` })
  }
  return opts
})

const statusSelectOptions = computed(() => [
  { value: 'all', label: t('flt_all_statuses') },
  { value: 'online', label: t('online') },
  { value: 'offline', label: t('offline') },
  { value: 'problem', label: t('flt_status_with_incidents') },
  { value: 'maint', label: t('flt_status_maint') },
])

const envSelectOptions = computed(() => [
  { value: '', label: t('flt_all_envs') },
  { value: 'production_core', label: 'Production Core' },
  { value: 'production_standard', label: 'Production Standard' },
  { value: 'non_production', label: 'Non-Production' },
])

const hasActiveFilters = computed(() => Boolean(
  props.group || (props.status && props.status !== 'all') || props.environment || props.search.trim()
))
</script>
