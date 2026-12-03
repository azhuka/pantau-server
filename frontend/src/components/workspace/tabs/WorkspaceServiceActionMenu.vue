<script setup>
defineProps({
  menuTarget: { type: Object, default: null },
  menuKind: { type: String, default: 'systemd' },
  dropdownStyle: { type: Object, default: () => ({}) },
  isOnline: { type: Boolean, default: true },
  isUnitActive: { type: Function, required: true },
  isProtected: { type: Function, required: true },
})

const emit = defineEmits([
  'exec',
  'test-config',
  'open-logs',
  'select-history',
  'toggle-ignore',
  'remove',
])

const WEBSERVER_UNITS = new Set(['nginx', 'apache2', 'httpd', 'lsws', 'lshttpd', 'openlitespeed'])
const isWebServerUnit = (name) => WEBSERVER_UNITS.has(String(name || '').trim().toLowerCase().replace(/\.service$/, ''))
</script>

<template>
  <Teleport to="body">
    <div v-if="menuTarget" @click.stop :style="dropdownStyle" class="rounded-lg bg-noc-card border border-cyan-800/80 shadow-2xl z-[100005] py-1 font-mono text-xs divide-y divide-gray-800 select-none">
      <template v-if="menuKind === 'systemd'">
        <div class="py-0.5">
          <button type="button" :disabled="!isOnline" @click="emit('exec', 'restart_service', menuTarget.name)" class="w-full px-3 py-1.5 text-left text-cyan-300 hover:bg-cyan-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed" :title="isOnline ? 'Restart service' : 'Server offline'">Restart</button>
          <button type="button" :disabled="!isOnline || isUnitActive(menuTarget)" @click="emit('exec', 'start_service', menuTarget.name)" class="w-full px-3 py-1.5 text-left text-emerald-300 hover:bg-emerald-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed" :title="isUnitActive(menuTarget) ? 'Service is already running' : 'Start service'">Start</button>
          <button type="button" :disabled="!isOnline || !isUnitActive(menuTarget)" @click="emit('exec', 'reload_service', menuTarget.name)" class="w-full px-3 py-1.5 text-left text-amber-300 hover:bg-amber-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed" :title="!isUnitActive(menuTarget) ? 'Service is not running' : 'Reload configuration'">Reload</button>
          <button v-if="isWebServerUnit(menuTarget.name)" type="button" :disabled="!isOnline" @click="emit('test-config', menuTarget.name)" class="w-full px-3 py-1.5 text-left text-sky-300 hover:bg-sky-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed" :title="isOnline ? 'Run web server config syntax check' : 'Server offline'">Test Config</button>
          <button type="button" :disabled="!isOnline || !isUnitActive(menuTarget) || isProtected(menuTarget.name)" @click="emit('exec', 'stop_service', menuTarget.name)" class="w-full px-3 py-1.5 text-left text-rose-400 hover:bg-rose-950/60 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed" :title="isProtected(menuTarget.name) ? 'Protected critical system service' : (!isUnitActive(menuTarget) ? 'Service is already stopped' : 'Stop service')">Stop</button>
        </div>
        <div class="py-0.5">
          <button v-if="menuTarget.boot !== 'enabled'" type="button" :disabled="!isOnline || menuTarget.boot === 'static' || menuTarget.boot === 'masked'" :title="!isOnline ? 'Server offline' : (menuTarget.boot === 'static' || menuTarget.boot === 'masked' ? `Unit is ${menuTarget.boot} and cannot be enabled` : 'Enable autostart on boot')" @click="emit('exec', 'enable_service', menuTarget.name)" class="w-full px-3 py-1.5 text-left text-gray-200 hover:bg-gray-800/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Enable Autostart</button>
          <button v-else type="button" :disabled="!isOnline || isProtected(menuTarget.name)" :title="!isOnline ? 'Server offline' : (isProtected(menuTarget.name) ? 'Protected critical system service' : 'Disable autostart on boot')" @click="emit('exec', 'disable_service', menuTarget.name)" class="w-full px-3 py-1.5 text-left text-gray-300 hover:bg-gray-800/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Disable Autostart</button>
          <button type="button" @click="emit('open-logs', { unit: menuTarget.name, status: menuTarget.sub || menuTarget.status || menuTarget.active, port: menuTarget.port })" class="w-full px-3 py-1.5 text-left text-gray-200 hover:bg-gray-800/80 cursor-pointer">View Logs</button>
        </div>
      </template>

      <template v-else-if="menuKind === 'monitored'">
        <div class="py-0.5">
          <button type="button" :disabled="!isOnline" :title="isOnline ? 'Restart service' : 'Server offline'" @click="emit('exec', 'restart_service', menuTarget.process_name || menuTarget.service_name)" class="w-full px-3 py-1.5 text-left text-cyan-300 hover:bg-cyan-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Restart Service</button>
          <button type="button" :disabled="!isOnline || menuTarget.status === 'up'" :title="!isOnline ? 'Server offline' : (menuTarget.status === 'up' ? 'Service is already running' : 'Start service')" @click="emit('exec', 'start_service', menuTarget.process_name || menuTarget.service_name)" class="w-full px-3 py-1.5 text-left text-emerald-300 hover:bg-emerald-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Start Service</button>
          <button v-if="isWebServerUnit(menuTarget.service_name || menuTarget.process_name)" type="button" :disabled="!isOnline" :title="isOnline ? 'Run web server config syntax check' : 'Server offline'" @click="emit('test-config', menuTarget.service_name || menuTarget.process_name)" class="w-full px-3 py-1.5 text-left text-sky-300 hover:bg-sky-950/80 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Test Config</button>
          <button type="button" :disabled="!isOnline || menuTarget.status !== 'up' || isProtected(menuTarget.service_name)" :title="!isOnline ? 'Server offline' : (isProtected(menuTarget.service_name) ? 'Protected critical system service' : (menuTarget.status !== 'up' ? 'Service is already stopped' : 'Stop service'))" @click="emit('exec', 'stop_service', menuTarget.process_name || menuTarget.service_name)" class="w-full px-3 py-1.5 text-left text-rose-400 hover:bg-rose-950/60 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Stop Service</button>
        </div>
        <div class="py-0.5">
          <button type="button" @click="emit('select-history', menuTarget)" class="w-full px-3 py-1.5 text-left text-gray-200 hover:bg-gray-800/80 cursor-pointer">View History</button>
          <button type="button" @click="emit('open-logs', { unit: menuTarget.service_name, processName: menuTarget.process_name, status: menuTarget.status, port: menuTarget.port })" class="w-full px-3 py-1.5 text-left text-gray-200 hover:bg-gray-800/80 cursor-pointer">View Logs</button>
          <button v-if="menuTarget.is_ignored" type="button" @click="emit('toggle-ignore', menuTarget, false)" class="w-full px-3 py-1.5 text-left text-emerald-300 hover:bg-emerald-950/60 cursor-pointer">Resume Monitoring</button>
          <button v-else type="button" :disabled="menuTarget.status === 'up'" :title="menuTarget.status === 'up' ? 'Only down/failed services can be ignored' : 'Ignore alert for this service'" @click="emit('toggle-ignore', menuTarget, true)" class="w-full px-3 py-1.5 text-left text-amber-300 hover:bg-amber-950/60 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed">Ignore Alert</button>
          <button type="button" @click="emit('remove', menuTarget)" class="w-full px-3 py-1.5 text-left text-rose-400 hover:bg-rose-950/60 cursor-pointer">Remove</button>
        </div>
      </template>
    </div>
  </Teleport>
</template>
