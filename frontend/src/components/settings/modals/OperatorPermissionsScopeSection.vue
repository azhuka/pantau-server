<script setup>
import { useI18n } from '../../../i18n'

const { t } = useI18n()

const props = defineProps({
  permissionsMeta: { type: Object, default: () => ({}) },
  serversList: { type: Array, default: () => [] },
  permissions: { type: Object, required: true },
  allowedServerIds: { type: Array, default: () => [] },
  scopeType: { type: String, default: 'all' },
  radioName: { type: String, default: 'scope_type' },
})

const emit = defineEmits(['update:scopeType', 'update:allowedServerIds'])

function applyPreset(preset) {
  const allKeys = Object.keys(props.permissionsMeta || {})
  if (preset === 'none') {
    allKeys.forEach(k => { props.permissions[k] = false })
  } else if (preset === 'full') {
    allKeys.forEach(k => { props.permissions[k] = true })
  } else if (preset === 'sysadmin') {
    allKeys.forEach(k => {
      props.permissions[k] = ['can_services', 'can_packages', 'can_terminal', 'can_cron', 'can_firewall'].includes(k)
    })
  } else if (preset === 'monitoring') {
    allKeys.forEach(k => {
      props.permissions[k] = ['can_audit', 'can_logs', 'can_export'].includes(k)
    })
  }
}

function selectAllServers(select) {
  emit('update:allowedServerIds', select ? props.serversList.map(s => s.id) : [])
}

function toggleServer(id, checked) {
  const next = new Set(props.allowedServerIds || [])
  if (checked) next.add(id)
  else next.delete(id)
  emit('update:allowedServerIds', [...next])
}
</script>

<template>
  <!-- Operator Permissions Matrix -->
  <div class="p-3 rounded-lg bg-noc-card border border-cyan-900/40 space-y-3">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <span class="text-[11px] font-bold text-cyan-400 uppercase tracking-wider">
        {{ t('settings_section_perms') || 'Operator Permissions Matrix' }}
      </span>
      <div class="flex items-center gap-1.5 flex-wrap">
        <button type="button" @click="applyPreset('full')" class="px-2 py-0.5 rounded text-[10px] font-bold bg-cyan-950/80 border border-cyan-500/40 text-cyan-300 hover:bg-cyan-800 transition cursor-pointer">{{ t('settings_preset_full') || 'Full Sudo' }}</button>
        <button type="button" @click="applyPreset('sysadmin')" class="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-950/80 border border-emerald-500/40 text-emerald-300 hover:bg-emerald-800 transition cursor-pointer">{{ t('settings_preset_sysadmin') || 'Maintenance' }}</button>
        <button type="button" @click="applyPreset('monitoring')" class="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-950/80 border border-amber-500/40 text-amber-300 hover:bg-amber-800 transition cursor-pointer">{{ t('settings_preset_monitoring') || 'Monitoring L1' }}</button>
        <button type="button" @click="applyPreset('none')" class="px-2 py-0.5 rounded text-[10px] text-gray-400 bg-gray-800/60 border border-gray-700 hover:text-white transition cursor-pointer">{{ t('settings_preset_clear') || 'Clear All' }}</button>
      </div>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 max-h-48 overflow-y-auto pr-1">
      <label
        v-for="(meta, permKey) in permissionsMeta"
        :key="permKey"
        class="flex items-start gap-2 p-2 rounded bg-noc-card-hover border border-gray-800 hover:border-cyan-800/60 transition cursor-pointer"
      >
        <input type="checkbox" v-model="permissions[permKey]" class="mt-0.5 rounded text-cyan-500 focus:ring-0 cursor-pointer" />
        <div class="text-[11px] leading-tight">
          <div class="font-bold text-gray-200">{{ t('perm_' + permKey) || meta.label }}</div>
          <div class="text-[10px] text-gray-400 mt-0.5">{{ t('perm_' + permKey + '_desc') || meta.desc }}</div>
        </div>
      </label>
    </div>
  </div>

  <!-- Monitored Assets Scope -->
  <div class="p-3 rounded-lg bg-noc-card border border-gray-800 space-y-3">
    <div class="flex items-center justify-between">
      <span class="text-[11px] font-bold text-cyan-400 uppercase tracking-wider">
        {{ t('settings_section_scope') || 'Monitored Assets Scope' }}
      </span>
    </div>

    <div class="space-y-2">
      <label class="flex items-center gap-2 cursor-pointer text-xs">
        <input type="radio" :name="radioName" value="all" :checked="scopeType === 'all'" @change="emit('update:scopeType', 'all')" class="text-cyan-500 focus:ring-0" />
        <span class="font-bold text-gray-200">{{ t('settings_scope_all') || 'All Servers (Global Operator)' }}</span>
      </label>
      <label class="flex items-center gap-2 cursor-pointer text-xs">
        <input type="radio" :name="radioName" value="custom" :checked="scopeType === 'custom'" @change="emit('update:scopeType', 'custom')" class="text-cyan-500 focus:ring-0" />
        <span class="font-bold text-gray-200">{{ t('settings_scope_specific') || 'Specific Permitted Servers' }}</span>
      </label>
    </div>

    <div v-if="scopeType === 'custom'" class="pt-2 border-t border-gray-800 space-y-2">
      <div class="flex items-center justify-between text-[11px] text-gray-400">
        <span>Select accessible servers:</span>
        <div class="flex gap-2">
          <button type="button" @click="selectAllServers(true)" class="text-cyan-400 hover:underline cursor-pointer">{{ t('settings_select_all') || 'Select All' }}</button>
          <button type="button" @click="selectAllServers(false)" class="text-gray-400 hover:underline cursor-pointer">{{ t('settings_clear_all') || 'Clear' }}</button>
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5 max-h-36 overflow-y-auto pr-1">
        <label
          v-for="s in serversList"
          :key="s.id"
          class="flex items-center gap-2 p-1.5 rounded bg-noc-card-hover border border-gray-800 text-[11px] cursor-pointer hover:border-cyan-800/60"
        >
          <input
            type="checkbox"
            :checked="(allowedServerIds || []).includes(s.id)"
            @change="toggleServer(s.id, $event.target.checked)"
            class="rounded text-cyan-500 focus:ring-0"
          />
          <span class="font-bold text-gray-200">{{ s.hostname }}</span>
          <span class="text-[10px] text-gray-500">({{ s.ip_address || s.ip }})</span>
        </label>
      </div>
    </div>
  </div>
</template>
