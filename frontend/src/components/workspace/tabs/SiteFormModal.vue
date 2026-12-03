<template>
  <Teleport to="body">
    <div v-if="showFormModal" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
      <div class="bg-noc-surface border border-cyan-500/50 rounded-xl w-full max-w-md p-4 space-y-3 font-mono text-xs shadow-2xl">
        <div class="flex items-center justify-between border-b border-gray-800 pb-2">
          <h3 class="font-bold text-cyan-300 text-sm">{{ editingId ? 'Edit Site' : 'Add Site' }}</h3>
          <button type="button" @click="$emit('close-form')" class="text-gray-400 hover:text-white cursor-pointer" title="Close">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <div v-if="formError" class="px-2.5 py-1.5 rounded bg-rose-950/60 border border-rose-700/70 text-rose-200 text-[11px]">{{ formError }}</div>
        <div class="space-y-2">
          <div><label class="text-gray-400 block mb-1">App Name</label><input v-model="form.app_name" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="e.g. Billing Portal" /></div>
          <div><label class="text-gray-400 block mb-1">Site URL</label><input v-model="form.site_url" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="https://app.example.com" /></div>
          <div>
            <label class="text-gray-400 block mb-1">Web Server</label>
            <select v-model="form.web_server" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100">
              <option value="nginx">nginx</option>
              <option value="nginx-proxy">nginx-proxy</option>
              <option value="apache2">apache2</option>
              <option value="httpd">httpd</option>
              <option value="caddy">caddy</option>
              <option value="openlitespeed">openlitespeed</option>
            </select>
          </div>
          <div><label class="text-gray-400 block mb-1">Directory Path</label><input v-model="form.root_path" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="/var/www/app/public" /></div>
          <div><label class="text-gray-400 block mb-1">Config File Path (Optional)</label><input v-model="form.config_path" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="/etc/nginx/sites-enabled/app.conf" /></div>
          <div><label class="text-gray-400 block mb-1">Upstream Target (Optional)</label><input v-model="form.upstream_target" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="http://127.0.0.1:3000" /></div>
          <div><label class="text-gray-400 block mb-1">Notes (Optional)</label><input v-model="form.notes" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="Production reverse proxy" /></div>
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-gray-800">
          <button type="button" @click="$emit('close-form')" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 hover:text-white cursor-pointer">Cancel</button>
          <button type="button" :disabled="saving" @click="$emit('submit')" class="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="saving ? 'Saving site...' : 'Save site'">{{ saving ? 'Saving...' : 'Save' }}</button>
        </div>
      </div>
    </div>

    <div v-if="confirmDeleteTarget" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
      <div class="bg-noc-surface border border-rose-500/50 rounded-xl w-full max-w-sm p-4 space-y-3 font-mono text-xs shadow-2xl">
        <h3 class="font-bold text-rose-300 text-sm">Remove Site</h3>
        <p class="text-gray-300">Remove <strong class="text-white">{{ confirmDeleteTarget.app_name }}</strong> ({{ confirmDeleteTarget.site_url }}) from the site inventory?</p>
        <div class="flex justify-end gap-2 pt-2 border-t border-gray-800">
          <button type="button" @click="$emit('cancel-delete')" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 hover:text-white cursor-pointer">Cancel</button>
          <button type="button" :disabled="deleting" @click="$emit('confirm-delete', confirmDeleteTarget)" class="px-3 py-1.5 rounded bg-rose-700 hover:bg-rose-600 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="deleting ? 'Removing site...' : 'Confirm remove site'">{{ deleting ? 'Removing...' : 'Remove' }}</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { useModalEsc } from '../../../utils/useModalEsc'

const props = defineProps({
  showFormModal: Boolean,
  editingId: { type: Number, default: null },
  form: { type: Object, required: true },
  formError: { type: String, default: '' },
  saving: Boolean,
  confirmDeleteTarget: { type: Object, default: null },
  deleting: Boolean,
})
const emit = defineEmits(['close-form', 'submit', 'cancel-delete', 'confirm-delete'])

useModalEsc(() => props.showFormModal, () => emit('close-form'))
useModalEsc(() => Boolean(props.confirmDeleteTarget), () => emit('cancel-delete'))
</script>
