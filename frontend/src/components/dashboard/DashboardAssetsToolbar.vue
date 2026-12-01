<template>
  <div class="bg-[#0b1324] border-b border-cyan-500/20 px-4 py-2.5 flex items-center justify-between flex-wrap gap-2">
    <div class="flex items-center gap-2.5 font-mono">
      <svg class="w-4 h-4 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
        <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
        <line x1="6" y1="6" x2="6.01" y2="6"/>
        <line x1="6" y1="18" x2="6.01" y2="18"/>
      </svg>
      <div>
        <h3 class="text-xs font-bold text-gray-100 tracking-wider uppercase">{{ t('dash_status_perf_title') }}</h3>
        <p class="text-[10px] text-gray-400 font-mono hidden sm:block">{{ t('dash_status_perf_sub') }}</p>
      </div>
    </div>

    <div class="flex items-center gap-2.5 font-mono flex-wrap">
      <div class="inline-flex bg-[#060a14] border border-cyan-900/40 rounded p-0.5 text-xs">
        <button
          @click="$emit('update:assetViewMode', 'table')"
          class="px-2 py-1 rounded transition cursor-pointer flex items-center gap-1.5"
          :class="assetViewMode === 'table' ? 'bg-cyan-950 text-cyan-300 font-bold border border-cyan-500/50' : 'text-gray-400 hover:text-white'"
          :title="t('dash_view_table')"
        >
          <span>{{ t('dash_view_table') }}</span>
        </button>
        <button
          @click="$emit('update:assetViewMode', 'grid')"
          class="px-2 py-1 rounded transition cursor-pointer flex items-center gap-1.5"
          :class="assetViewMode === 'grid' ? 'bg-cyan-950 text-cyan-300 font-bold border border-cyan-500/50' : 'text-gray-400 hover:text-white'"
          :title="t('dash_view_grid')"
        >
          <span>{{ t('dash_view_grid') }}</span>
        </button>
      </div>

      <div v-if="assetViewMode === 'table'" class="inline-flex bg-[#060a14] border border-cyan-900/40 rounded p-0.5 text-xs">
        <button
          @click="$emit('update:tableDensity', 'compact')"
          class="px-2 py-1 rounded transition cursor-pointer font-bold"
          :class="tableDensity === 'compact' ? 'bg-cyan-950 text-cyan-300 border border-cyan-500/50' : 'text-gray-400 hover:text-white'"
          :title="t('dash_density_compact')"
        >=</button>
        <button
          @click="$emit('update:tableDensity', 'standard')"
          class="px-2 py-1 rounded transition cursor-pointer font-bold"
          :class="tableDensity === 'standard' ? 'bg-cyan-950 text-cyan-300 border border-cyan-500/50' : 'text-gray-400 hover:text-white'"
          :title="t('dash_density_standard')"
        >≡</button>
      </div>

      <button
        type="button"
        @click="$emit('toggle-kiosk')"
        class="w-[28px] h-[28px] rounded border border-cyan-900/50 bg-[#060a14] text-gray-300 hover:text-cyan-300 hover:border-cyan-500/50 transition cursor-pointer inline-flex items-center justify-center"
        title="NOC Wallboard (Fullscreen)"
        aria-label="NOC Wallboard (Fullscreen)"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/>
          <line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/>
        </svg>
      </button>

      <select
        :value="selectedGroup"
        @change="$emit('update:selectedGroup', $event.target.value)"
        class="bg-[#060a14] border border-cyan-900/50 focus:border-cyan-400 rounded px-2.5 py-1 text-xs text-gray-200 outline-none transition cursor-pointer"
      >
        <option value="">{{ t('dash_all_groups') }}</option>
        <option v-for="grp in groupMeta.groups" :key="grp" :value="grp">{{ grp }} ({{ groupMeta.counts[grp] }})</option>
        <option v-if="groupMeta.ungroupedCount > 0" value="__none__">{{ t('flt_ungrouped') }} ({{ groupMeta.ungroupedCount }})</option>
      </select>

      <input
        :value="assetFilter"
        @input="$emit('update:assetFilter', $event.target.value)"
        type="search"
        :placeholder="t('dash_search_placeholder')"
        class="bg-[#060a14] border border-cyan-900/50 focus:border-cyan-400 rounded px-2.5 py-1 text-xs text-gray-100 placeholder-gray-500 w-56 outline-none transition"
      />

      <button
        v-if="selectedGroup || assetFilter.trim()"
        type="button"
        @click="$emit('reset-filters')"
        class="px-2 py-1 rounded bg-[#060a14] border border-amber-700/50 text-amber-300 hover:border-amber-400 text-[11px] font-mono font-bold transition cursor-pointer"
        title="Reset dashboard asset filter"
      >
        {{ t('flt_reset') }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from '../../i18n'

defineProps({
  assetViewMode: { type: String, default: 'table' },
  tableDensity: { type: String, default: 'standard' },
  selectedGroup: { type: String, default: '' },
  assetFilter: { type: String, default: '' },
  groupMeta: { type: Object, default: () => ({ groups: [], counts: {}, ungroupedCount: 0 }) }
})

defineEmits(['update:assetViewMode', 'update:tableDensity', 'update:selectedGroup', 'update:assetFilter', 'toggle-kiosk', 'reset-filters'])

const { t } = useI18n()
</script>
