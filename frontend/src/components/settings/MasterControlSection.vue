<template>
  <div class="space-y-6">
    <!-- Flash Banner -->
    <div
      v-if="flashMsg"
      class="p-3 rounded-lg border text-xs font-mono flex items-center justify-between"
      :class="flashType === 'success' ? 'bg-emerald-950/60 border-emerald-800 text-emerald-300' : 'bg-rose-950/60 border-rose-800 text-rose-300'"
    >
      <span>{{ flashMsg }}</span>
      <button @click="flashMsg = ''" class="text-gray-400 hover:text-white ml-2 cursor-pointer" title="Dismiss" aria-label="Dismiss">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      </button>
    </div>

    <!-- Stat Cards KPI Strip -->
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 font-mono">
      <div class="p-3 rounded-lg bg-noc-card border border-gray-800 text-center">
        <div class="text-[10px] text-gray-400 uppercase font-semibold">{{ t('mc_db_size') }}</div>
        <div class="text-lg font-extrabold text-cyan-300 mt-0.5">{{ mcStatus?.database?.total_size_mb || '0' }} <span class="text-xs font-normal text-gray-400">MB</span></div>
        <div class="text-[10px] text-gray-400 mt-1">{{ mcStatus?.database?.tables?.length || 0 }} {{ t('tbl_registered') }}</div>
      </div>

      <div class="p-3 rounded-lg bg-noc-card border border-gray-800 text-center">
        <div class="text-[10px] text-gray-400 uppercase font-semibold">{{ t('mc_host_ram') }}</div>
        <div class="text-lg font-extrabold text-emerald-300 mt-0.5">{{ formatBytes(mcStatus?.memory?.used) }}</div>
        <div class="text-[10px] text-gray-400 mt-1">Total: {{ formatBytes(mcStatus?.memory?.total) }} ({{ mcStatus?.memory?.percent || 0 }}%)</div>
      </div>

      <div class="p-3 rounded-lg bg-noc-card border border-gray-800 text-center">
        <div class="text-[10px] text-gray-400 uppercase font-semibold">{{ t('mc_host_cpu') }}</div>
        <div class="text-lg font-extrabold text-amber-300 mt-0.5">{{ mcStatus?.cpu?.cpu_percent != null ? mcStatus.cpu.cpu_percent + '%' : 'N/A' }}</div>
        <div class="text-[10px] text-gray-400 mt-1">{{ mcStatus?.cpu?.cores || 1 }} Cores</div>
      </div>

      <div class="p-3 rounded-lg bg-noc-card border border-gray-800 text-center">
        <div class="text-[10px] text-gray-400 uppercase font-semibold">{{ t('mc_host_uptime') }}</div>
        <div class="text-lg font-extrabold text-purple-300 mt-0.5">{{ formatUptime(mcStatus?.uptime) }}</div>
        <div class="text-[10px] text-gray-400 mt-1">Host uptime</div>
      </div>
    </div>

    <!-- Section 1: Global Incident Thresholds -->
    <MasterControlThresholdsCard
      :th-form="thForm"
      :saving-thresholds="savingThresholds"
      @reset="handleResetThresholds"
      @save="handleSaveThresholds"
    />

    <!-- Section 2: AI Incident Advisor -->
    <MasterControlAiAdvisorCard />

    <!-- Section 3: MySQL Database Storage & Table Optimization -->
    <div class="p-4 rounded-xl bg-noc-surface border border-cyan-900/40 relative space-y-4">
      <div class="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h3 class="text-xs font-bold text-gray-200 uppercase tracking-widest flex items-center gap-2">
            <span>{{ t('mc_db_storage_title') }}</span>
          </h3>
          <p class="text-xs text-gray-400 font-mono mt-0.5">{{ t('mc_db_storage_subtitle') }}</p>
        </div>

        <button
          @click="handleOptimizeDb"
          :disabled="optimizingDb"
          title="Optimize MySQL tables to reclaim space"
          class="px-3 py-1.5 rounded bg-emerald-700 hover:bg-emerald-600 disabled:opacity-50 text-white text-xs font-mono font-bold transition cursor-pointer flex items-center gap-1.5 shadow-sm"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>
          <span>{{ optimizingDb ? 'Optimizing...' : t('mc_optimize_db_btn') }}</span>
        </button>
      </div>

      <!-- Table Storage Breakdown -->
      <div class="overflow-x-auto border border-gray-800/80 rounded-lg">
        <table class="w-full text-left font-mono border-collapse text-xs">
          <thead>
            <tr class="bg-noc-card border-b border-gray-800 text-[11px] text-gray-400 uppercase font-bold tracking-wider">
              <th class="py-2.5 px-3">{{ t('mc_col_table_name') }}</th>
              <th class="py-2.5 px-3 text-right">{{ t('mc_col_est_rows') }}</th>
              <th class="py-2.5 px-3 text-right">{{ t('mc_col_table_size') }}</th>
              <th class="py-2.5 px-3 text-right">{{ t('mc_col_storage_share') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-800/60">
            <tr v-for="tbl in mcStatus?.database?.tables || []" :key="tbl.table" class="hover:bg-gray-800/20 transition-colors">
              <td class="py-2.5 px-3 font-bold text-gray-200">{{ tbl.table }}</td>
              <td class="py-2.5 px-3 text-right text-gray-400">{{ Number(tbl.rows).toLocaleString() }}</td>
              <td class="py-2.5 px-3 text-right font-bold text-cyan-300">{{ tbl.size_mb }} MB</td>
              <td class="py-2.5 px-3 text-right text-gray-400">{{ getTablePercentage(tbl.size_mb) }}%</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from '../../i18n'
import { formatBytes, formatUptime } from '../../utils/formatters'
import { useMasterControl } from '../../utils/useMasterControl'
import MasterControlThresholdsCard from './MasterControlThresholdsCard.vue'
import MasterControlAiAdvisorCard from './MasterControlAiAdvisorCard.vue'

const { t } = useI18n()

const {
  mcStatus, flashMsg, flashType, savingThresholds, optimizingDb, thForm,
  handleSaveThresholds, handleResetThresholds, handleOptimizeDb, getTablePercentage,
} = useMasterControl()
</script>
