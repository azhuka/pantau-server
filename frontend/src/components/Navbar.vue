<template>
  <header class="bg-noc-surface/95 border-b border-cyan-500/20 px-4 sm:px-6 h-14 flex items-center justify-between sticky top-0 z-40 select-none backdrop-blur-md shadow-[0_4px_20px_rgba(0,0,0,0.6)]">
    <!-- LEFT: BRAND & TACTICAL NAVIGATION -->
    <div class="flex items-center gap-3 min-w-0">
      <!-- Mobile Drawer Trigger -->
      <button
        type="button"
        @click="mobileMenuOpen = !mobileMenuOpen"
        class="md:hidden p-1.5 rounded border border-gray-800 bg-gray-900/70 text-gray-300 hover:text-white cursor-pointer"
        title="Open Navigation Menu"
        aria-label="Open Navigation Menu"
      >
        <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/>
        </svg>
      </button>
      <!-- Brand -->
      <div class="flex items-center gap-2.5 cursor-pointer group shrink-0" @click="$emit('nav', 'dashboard')">
        <div class="w-8 h-8 rounded bg-cyan-950/60 border border-cyan-400/50 flex items-center justify-center text-cyan-300 shadow-[0_0_12px_rgba(56,189,248,0.35)] group-hover:border-cyan-300 transition-all shrink-0">
          <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
            <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
            <line x1="6" y1="6" x2="6.01" y2="6"/>
            <line x1="6" y1="18" x2="6.01" y2="18"/>
          </svg>
        </div>
        <div class="shrink-0">
          <div class="font-bold text-sm tracking-wider text-gray-100 flex items-center gap-2 font-mono whitespace-nowrap">
            <span class="text-cyan-400 font-extrabold">{{ t('app_name') }}</span>
            <span class="text-[10px] font-mono font-bold px-1.5 py-0.2 rounded bg-cyan-950/80 text-cyan-300 border border-cyan-800/60 tracking-normal">
              v0.1.219
            </span>
          </div>
          <div class="text-[10px] text-gray-400 tracking-wider font-mono uppercase whitespace-nowrap">
            ASSET TELEMETRY &amp; NOC CONTROL
          </div>
        </div>
      </div>

      <!-- Navigation -->
      <nav class="hidden md:flex items-center gap-1 border-l border-gray-800/80 pl-3 text-xs font-mono overflow-x-auto no-scrollbar">
        <!-- 1: DASHBOARD -->
        <button
          @click="$emit('nav', 'dashboard')"
          :class="[
            'px-2.5 py-1.5 rounded transition-all cursor-pointer flex items-center gap-1.5 font-semibold tracking-wide border whitespace-nowrap shrink-0',
            activeTab === 'dashboard'
              ? 'bg-cyan-950/50 text-cyan-300 border-cyan-500/60 font-bold shadow-[0_0_10px_rgba(56,189,248,0.2)]'
              : 'text-gray-400 hover:text-gray-100 hover:bg-gray-800/40 border-transparent'
          ]"
        >
          <span>{{ t('nav_dashboard') }}</span>
        </button>

        <!-- 2: INCIDENTS -->
        <button
          @click="$emit('nav', 'incidents')"
          :class="[
            'px-2.5 py-1.5 rounded transition-all cursor-pointer flex items-center gap-1.5 font-semibold tracking-wide border whitespace-nowrap shrink-0',
            activeTab === 'incidents'
              ? 'bg-cyan-950/50 text-cyan-300 border-cyan-500/60 font-bold shadow-[0_0_10px_rgba(56,189,248,0.2)]'
              : 'text-gray-400 hover:text-gray-100 hover:bg-gray-800/40 border-transparent'
          ]"
        >
          <span>{{ t('nav_incidents') }}</span>
        </button>

        <!-- 3: ASSET INVENTORY -->
        <button
          @click="$emit('nav', 'assets')"
          :class="[
            'px-2.5 py-1.5 rounded transition-all cursor-pointer flex items-center gap-1.5 font-semibold tracking-wide border whitespace-nowrap shrink-0',
            activeTab === 'assets'
              ? 'bg-cyan-950/50 text-cyan-300 border-cyan-500/60 font-bold shadow-[0_0_10px_rgba(56,189,248,0.2)]'
              : 'text-gray-400 hover:text-gray-100 hover:bg-gray-800/40 border-transparent'
          ]"
        >
          <span>{{ t('nav_assets') }}</span>
        </button>

        <!-- 4: AUDIT TRAIL -->
        <button
          v-if="user?.is_master_admin || user?.permissions?.can_audit"
          @click="$emit('nav', 'audit')"
          :class="[
            'px-2.5 py-1.5 rounded transition-all cursor-pointer flex items-center gap-1.5 font-semibold tracking-wide border whitespace-nowrap shrink-0',
            activeTab === 'audit'
              ? 'bg-cyan-950/50 text-cyan-300 border-cyan-500/60 font-bold shadow-[0_0_10px_rgba(56,189,248,0.2)]'
              : 'text-gray-400 hover:text-gray-100 hover:bg-gray-800/40 border-transparent'
          ]"
        >
          <span>{{ t('nav_audit') }}</span>
        </button>

        <!-- 5: SETTINGS & RBAC -->
        <button
          v-if="user?.is_master_admin || user?.permissions?.can_manage_users || user?.permissions?.can_manage_viewers"
          @click="$emit('nav', 'settings')"
          :class="[
            'px-2.5 py-1.5 rounded transition-all cursor-pointer flex items-center gap-1.5 font-semibold tracking-wide border whitespace-nowrap shrink-0',
            activeTab === 'settings'
              ? 'bg-cyan-950/50 text-cyan-300 border-cyan-500/60 font-bold shadow-[0_0_10px_rgba(56,189,248,0.2)]'
              : 'text-gray-400 hover:text-gray-100 hover:bg-gray-800/40 border-transparent'
          ]"
        >
          <span>{{ t('nav_settings') }}</span>
        </button>
      </nav>
    </div>

    <!-- RIGHT: LIVE STATUS, FULLSCREEN & OPERATOR PROFILE -->
    <div class="flex items-center gap-2 shrink-0">
      <!-- Live Heartbeat Beacon -->
      <div class="hidden xl:flex items-center gap-2 px-2.5 py-1 rounded bg-noc-void border border-cyan-900/40 text-xs font-mono font-semibold text-emerald-400 whitespace-nowrap shrink-0">
        <span class="w-2 h-2 rounded-full bg-emerald-400 beacon-live beacon-radar shrink-0"></span>
        <span class="tracking-wider text-[11px]">LIVE</span>
      </div>

      <!-- NOC Wallboard Fullscreen Toggle (Dashboard) -->
      <button
        v-if="activeTab === 'dashboard'"
        type="button"
        @click="toggleFullscreen"
        class="w-[28px] h-[28px] rounded border border-cyan-900/50 bg-noc-void text-gray-300 hover:text-cyan-300 hover:border-cyan-500/50 transition cursor-pointer inline-flex items-center justify-center shrink-0"
        :class="{ 'border-cyan-500/70 text-cyan-300 bg-cyan-950/60': isFullscreen }"
        :title="isFullscreen ? 'Exit Fullscreen (NOC Wallboard)' : 'NOC Wallboard (Fullscreen)'"
        :aria-label="isFullscreen ? 'Exit Fullscreen' : 'NOC Wallboard (Fullscreen)'"
      >
        <svg v-if="!isFullscreen" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/>
          <line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/>
        </svg>
        <svg v-else class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="4 14 10 14 10 20"/><polyline points="20 10 14 10 14 4"/>
          <line x1="14" y1="10" x2="21" y2="3"/><line x1="3" y1="21" x2="10" y2="14"/>
        </svg>
      </button>

      <NavbarUserMenu
        :user="user"
        @open-theme="$emit('open-theme')"
        @logout="$emit('logout')"
        @login-click="$emit('login-click')"
      />
    </div>
  </header>

  <!-- Mobile Navigation Drawer -->
  <div
    v-if="mobileMenuOpen"
    class="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm md:hidden flex"
    @click.self="mobileMenuOpen = false"
  >
    <div class="w-64 bg-noc-surface border-r border-cyan-500/30 h-full p-4 flex flex-col gap-2 font-mono text-xs shadow-2xl">
      <div class="flex items-center justify-between pb-3 border-b border-gray-800 mb-1">
        <span class="font-bold text-cyan-400">{{ t('app_name') }}</span>
        <button type="button" @click="mobileMenuOpen = false" class="p-1 text-gray-400 hover:text-white cursor-pointer" title="Close">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>
      <button
        v-for="item in mobileNavItems"
        :key="item.id"
        type="button"
        @click="$emit('nav', item.id); mobileMenuOpen = false"
        :class="[
          'w-full text-left px-3 py-2 rounded border transition cursor-pointer font-semibold',
          activeTab === item.id
            ? 'bg-cyan-950/60 text-cyan-300 border-cyan-500/50'
            : 'text-gray-300 border-transparent hover:bg-gray-800/60'
        ]"
      >
        {{ item.label }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../i18n'
import NavbarUserMenu from './NavbarUserMenu.vue'

const props = defineProps({
  activeTab: String,
  serverCount: Number,
  problemCount: Number,
  sshAlertCount: Number,
  user: Object,
})

defineEmits(['nav', 'logout', 'login-click', 'open-theme'])

const { t } = useI18n()
const mobileMenuOpen = ref(false)
const isFullscreen = ref(Boolean(document.fullscreenElement))

function syncFullscreen() {
  isFullscreen.value = Boolean(document.fullscreenElement)
}

function toggleFullscreen() {
  if (!document.fullscreenElement) {
    document.documentElement.requestFullscreen?.().catch(() => {})
  } else {
    document.exitFullscreen?.().catch(() => {})
  }
}

onMounted(() => document.addEventListener('fullscreenchange', syncFullscreen))
onUnmounted(() => document.removeEventListener('fullscreenchange', syncFullscreen))

const mobileNavItems = computed(() => {
  const items = [
    { id: 'dashboard', label: t('nav_dashboard') },
    { id: 'incidents', label: t('nav_incidents') },
    { id: 'assets', label: t('nav_assets') },
  ]
  if (props.user?.is_master_admin || props.user?.permissions?.can_audit) {
    items.push({ id: 'audit', label: t('nav_audit') })
  }
  if (props.user?.is_master_admin || props.user?.permissions?.can_manage_users || props.user?.permissions?.can_manage_viewers) {
    items.push({ id: 'settings', label: t('nav_settings') })
  }
  return items
})
</script>
