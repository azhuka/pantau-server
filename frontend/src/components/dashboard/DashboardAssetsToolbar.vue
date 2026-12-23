<template>
  <div class="bg-noc-card border-b border-noc-border px-4 py-2.5 flex items-center justify-between flex-wrap gap-2">
    <div class="flex items-center gap-2.5">
      <svg class="w-4 h-4 text-noc-muted shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
        <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
        <line x1="6" y1="6" x2="6.01" y2="6"/>
        <line x1="6" y1="18" x2="6.01" y2="18"/>
      </svg>
      <div>
        <h3 class="text-xs font-semibold text-noc-text tracking-wide uppercase">{{ t('dash_status_perf_title') }}</h3>
        <p class="text-[11px] text-noc-muted hidden sm:block">{{ t('dash_status_perf_sub') }}</p>
      </div>
    </div>

    <div class="flex items-center gap-2.5 flex-wrap">
      <div class="inline-flex bg-noc-void border border-noc-border rounded-md p-0.5 text-xs">
        <button
          @click="$emit('update:assetViewMode', 'table')"
          class="px-2 py-1 rounded transition cursor-pointer flex items-center gap-1.5 border"
          :class="assetViewMode === 'table' ? 'noc-accent-active font-semibold' : 'border-transparent text-noc-muted hover:text-noc-text'"
        >
          <span>{{ t('dash_view_table') }}</span>
        </button>
        <button
          @click="$emit('update:assetViewMode', 'grid')"
          class="px-2 py-1 rounded transition cursor-pointer flex items-center gap-1.5 border"
          :class="assetViewMode === 'grid' ? 'noc-accent-active font-semibold' : 'border-transparent text-noc-muted hover:text-noc-text'"
        >
          <span>{{ t('dash_view_grid') }}</span>
        </button>
      </div>

      <div v-if="assetViewMode === 'table'" class="inline-flex bg-noc-void border border-noc-border rounded-md p-0.5 text-xs font-mono">
        <button
          @click="$emit('update:tableDensity', 'compact')"
          class="p-1.5 rounded transition cursor-pointer border inline-flex items-center justify-center"
          :class="tableDensity === 'compact' ? 'noc-accent-active' : 'border-transparent text-noc-muted hover:text-noc-text'"
          :title="t('dash_density_compact')"
          :aria-label="t('dash_density_compact')"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/></svg>
        </button>
        <button
          @click="$emit('update:tableDensity', 'standard')"
          class="p-1.5 rounded transition cursor-pointer border inline-flex items-center justify-center"
          :class="tableDensity === 'standard' ? 'noc-accent-active' : 'border-transparent text-noc-muted hover:text-noc-text'"
          :title="t('dash_density_standard')"
          :aria-label="t('dash_density_standard')"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
        </button>
      </div>

      <NocSelect
        :model-value="selectedGroup"
        :options="groupOptions"
        :aria-label="t('dash_all_groups')"
        @update:model-value="$emit('update:selectedGroup', $event)"
      />

      <input
        :value="assetFilter"
        @input="$emit('update:assetFilter', $event.target.value)"
        type="search"
        :placeholder="t('dash_search_placeholder')"
        class="bg-noc-void border border-noc-border focus:border-noc-accent rounded-md px-2.5 py-1 text-xs text-noc-text placeholder-noc-muted w-full sm:w-56 outline-none transition"
      />

      <button
        v-if="selectedGroup || assetFilter.trim()"
        type="button"
        @click="$emit('reset-filters')"
        class="px-2.5 py-1 rounded-md bg-noc-void border text-[11px] font-semibold transition cursor-pointer"
        style="border-color: var(--status-warn-border); color: var(--status-warn-text);"
      >
        {{ t('flt_reset') }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from '../../i18n'
import NocSelect from '../common/NocSelect.vue'

const props = defineProps({
  assetViewMode: { type: String, default: 'table' },
  tableDensity: { type: String, default: 'standard' },
  selectedGroup: { type: String, default: '' },
  assetFilter: { type: String, default: '' },
  groupMeta: { type: Object, default: () => ({ groups: [], counts: {}, ungroupedCount: 0 }) }
})

defineEmits(['update:assetViewMode', 'update:tableDensity', 'update:selectedGroup', 'update:assetFilter', 'reset-filters'])

const { t } = useI18n()

const groupOptions = computed(() => {
  const opts = [{ value: '', label: t('dash_all_groups') }]
  for (const grp of props.groupMeta?.groups || []) {
    opts.push({ value: grp, label: `${grp} (${props.groupMeta.counts?.[grp] ?? 0})` })
  }
  if ((props.groupMeta?.ungroupedCount ?? 0) > 0) {
    opts.push({ value: '__none__', label: `${t('flt_ungrouped')} (${props.groupMeta.ungroupedCount})` })
  }
  return opts
})
</script>
