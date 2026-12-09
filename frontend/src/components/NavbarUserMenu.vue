<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from '../i18n'

defineProps({
  user: { type: Object, default: null },
})

const emit = defineEmits(['open-theme', 'logout', 'login-click'])
const { t } = useI18n()

const userMenuOpen = ref(false)
const userMenuRef = ref(null)

function handleDocClick(e) {
  if (userMenuOpen.value && userMenuRef.value && !userMenuRef.value.contains(e.target)) {
    userMenuOpen.value = false
  }
}

function handleDocKeydown(e) {
  if (userMenuOpen.value && e.key === 'Escape') {
    userMenuOpen.value = false
  }
}

onMounted(() => {
  document.addEventListener('click', handleDocClick)
  document.addEventListener('keydown', handleDocKeydown)
})

onUnmounted(() => {
  document.removeEventListener('click', handleDocClick)
  document.removeEventListener('keydown', handleDocKeydown)
})
</script>

<template>
  <div v-if="user" ref="userMenuRef" class="relative border-l border-noc-border pl-3 shrink-0">
    <button
      type="button"
      @click="userMenuOpen = !userMenuOpen"
      class="flex items-center gap-2 px-2 py-1 rounded border border-transparent hover:border-noc-border hover:bg-noc-card-hover transition cursor-pointer"
      :aria-expanded="userMenuOpen"
      aria-haspopup="menu"
    >
      <div class="text-right">
        <div class="text-xs font-semibold text-noc-text leading-none mb-1 whitespace-nowrap">{{ user.username }}</div>
        <div class="flex items-center justify-end">
          <span v-if="user.is_master_admin || user.role === 'master_admin'" class="px-1.5 py-0.5 rounded text-[9px] font-semibold border tracking-wide" style="background-color: var(--status-info-bg); color: var(--status-info-text); border-color: var(--status-info-border);">MASTER ADMIN</span>
          <span v-else-if="user.is_operator || user.role === 'operator'" class="px-1.5 py-0.5 rounded text-[9px] font-semibold border tracking-wide" style="background-color: var(--status-ok-bg); color: var(--status-ok-text); border-color: var(--status-ok-border);">OPERATOR</span>
          <span v-else-if="user.is_viewer || user.role === 'viewer'" class="px-1.5 py-0.5 rounded text-[9px] font-semibold border tracking-wide" style="background-color: var(--status-neutral-bg); color: var(--status-neutral-text); border-color: var(--status-neutral-border);">VIEWER</span>
          <span v-else class="px-1.5 py-0.5 rounded text-[9px] font-semibold border tracking-wide uppercase" style="background-color: var(--status-neutral-bg); color: var(--status-neutral-text); border-color: var(--status-neutral-border);">{{ user.role }}</span>
        </div>
      </div>
      <svg class="w-3.5 h-3.5 text-noc-muted transition-transform" :class="userMenuOpen ? 'rotate-180 text-noc-accent' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <polyline points="6 9 12 15 18 9"/>
      </svg>
    </button>

    <!-- Floating Operator Menu -->
    <div v-if="userMenuOpen" role="menu" class="absolute right-0 mt-2 w-48 rounded-md border border-noc-border bg-noc-card shadow-lg py-1 text-xs z-50">
      <button type="button" role="menuitem" @click="userMenuOpen = false; emit('open-theme')" class="w-full px-3 py-2 text-left text-noc-sub hover:bg-noc-card-hover hover:text-noc-text flex items-center gap-2.5 transition cursor-pointer">
        <svg class="w-4 h-4 text-noc-muted" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>
        </svg>
        <span>UI Settings</span>
      </button>
      <div class="my-1 border-t border-noc-border"></div>
      <button type="button" role="menuitem" @click="userMenuOpen = false; emit('logout')" class="w-full px-3 py-2 text-left hover:bg-noc-card-hover flex items-center gap-2.5 transition cursor-pointer" style="color: var(--status-danger-text);">
        <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>
        </svg>
        <span>{{ t('nav_logout') }}</span>
      </button>
    </div>
  </div>

  <div v-else>
    <button @click="emit('login-click')" class="text-xs px-3 py-1.5 rounded-md bg-cyan-700 hover:bg-cyan-600 text-white font-semibold transition cursor-pointer">
      {{ t('nav_login') }}
    </button>
  </div>
</template>
