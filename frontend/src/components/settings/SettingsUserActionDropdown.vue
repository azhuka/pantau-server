<template>
  <Teleport to="body">
    <div
      v-if="user"
      @click.stop
      :style="dropdownStyle"
      class="z-[9999] rounded-lg bg-noc-card border border-cyan-800/80 shadow-lg py-1 text-xs divide-y divide-gray-800 transition-all select-none"
    >
      <div class="py-0.5">
        <button
          v-if="user.role === 'operator' && profile?.is_master_admin"
          type="button"
          @click="$emit('edit-permissions', user)"
          class="w-full px-3 py-1.5 text-left text-cyan-300 hover:text-white hover:bg-cyan-950/80 flex items-center gap-2 cursor-pointer transition font-bold"
        >
          <svg class="w-3.5 h-3.5 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
          <span>{{ t('settings_action_perms') }}</span>
        </button>

        <button
          v-if="canManageTarget && user.id !== profile?.id"
          type="button"
          @click="$emit('reset-password', user)"
          class="w-full px-3 py-1.5 text-left text-gray-200 hover:text-white hover:bg-cyan-950/80 flex items-center gap-2 cursor-pointer transition"
        >
          <svg class="w-3.5 h-3.5 text-yellow-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
          <span>{{ t('settings_action_reset') }}</span>
        </button>

        <button
          v-if="profile?.is_master_admin && user.id !== profile?.id && user.totp_enabled"
          type="button"
          @click="$emit('manage-2fa', user)"
          class="w-full px-3 py-1.5 text-left text-amber-300 hover:text-white hover:bg-cyan-950/80 flex items-center gap-2 cursor-pointer transition"
        >
          <svg class="w-3.5 h-3.5 text-amber-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
          <span>{{ t('settings_action_manage_2fa') }}</span>
        </button>
      </div>

      <div v-if="user.role !== 'master_admin' && user.id !== profile?.id && canManageTarget" class="py-0.5">
        <button
          type="button"
          @click="$emit('toggle-status', user)"
          class="w-full px-3 py-1.5 text-left flex items-center gap-2 cursor-pointer transition"
          :class="user.is_active ? 'text-amber-400 hover:bg-amber-950/60' : 'text-emerald-400 hover:bg-emerald-950/60'"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="4.93" y1="4.93" x2="19.07" y2="19.07"/></svg>
          <span>{{ user.is_active ? t('settings_action_lock') : t('settings_action_unlock') }}</span>
        </button>

        <button
          type="button"
          @click="$emit('delete-user', user)"
          class="w-full px-3 py-1.5 text-left text-rose-400 hover:bg-rose-950/60 flex items-center gap-2 cursor-pointer transition font-bold"
        >
          <svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg>
          <span>{{ t('settings_action_delete') }}</span>
        </button>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from '../../i18n'

const props = defineProps({
  user: { type: Object, default: null },
  profile: { type: Object, default: null },
  dropdownStyle: { type: Object, default: () => ({}) }
})

defineEmits(['edit-permissions', 'reset-password', 'manage-2fa', 'toggle-status', 'delete-user'])

const { t } = useI18n()
const canManageTarget = computed(() =>
  Boolean(props.profile?.is_master_admin || props.profile?.permissions?.can_manage_users || (props.profile?.permissions?.can_manage_viewers && props.user?.role === 'viewer'))
)
</script>
