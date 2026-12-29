<template>
  <header class="bg-noc-surface border-b border-noc-border px-4 sm:px-6 h-14 flex items-center justify-between sticky top-0 z-40 select-none">
    <!-- Brand and primary navigation -->
    <div class="flex items-center gap-3 min-w-0">
      <!-- Mobile Drawer Trigger -->
      <button
        type="button"
        @click="mobileMenuOpen = !mobileMenuOpen"
        class="md:hidden p-1.5 rounded border border-noc-border bg-noc-card text-noc-sub hover:text-noc-text cursor-pointer"
        title="Navigation menu"
        aria-label="Navigation menu"
      >
        <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/>
        </svg>
      </button>
      <!-- Brand -->
      <button type="button" class="flex items-center gap-2.5 cursor-pointer group shrink-0 text-left bg-transparent border-0 p-0" @click="$emit('nav', 'dashboard')" aria-label="Go to dashboard">
        <div class="w-8 h-8 rounded-md bg-noc-card border border-noc-border flex items-center justify-center group-hover:border-noc-border-strong transition-colors shrink-0 text-noc-accent">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
            <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
            <line x1="6" y1="6" x2="6.01" y2="6"/>
            <line x1="6" y1="18" x2="6.01" y2="18"/>
          </svg>
        </div>
        <div class="shrink-0">
          <div class="font-bold text-sm tracking-tight text-noc-text flex items-center gap-2 whitespace-nowrap">
            <span>{{ t('app_name') }}</span>
            <span v-if="controlPlane.appVersion" class="text-[10px] font-mono font-medium px-1.5 py-0.5 rounded bg-noc-elevated text-noc-sub border border-noc-border">
              v{{ controlPlane.appVersion }}
            </span>
          </div>
          <div class="text-[10px] text-noc-muted tracking-wide uppercase whitespace-nowrap">
            Server Monitoring &amp; Control
          </div>
        </div>
      </button>

      <!-- Navigation -->
      <nav class="hidden md:flex items-center gap-1 border-l border-noc-border pl-3 text-[13px] overflow-x-auto no-scrollbar">
        <button
          v-for="item in navItems"
          :key="item.id"
          type="button"
          @click="$emit('nav', item.id)"
          :class="[
            'px-2.5 py-1.5 rounded-md transition-colors cursor-pointer flex items-center gap-1.5 font-medium border whitespace-nowrap shrink-0',
            activeTab === item.id
              ? 'noc-accent-active font-semibold'
              : 'text-noc-muted hover:text-noc-text hover:bg-noc-card-hover border-transparent'
          ]"
        >
          <span>{{ item.label }}</span>
        </button>
      </nav>
    </div>

    <!-- Live status, clock, fullscreen, and operator profile -->
    <div class="flex items-center gap-2 shrink-0">
      <NavbarClockPopover />

      <!-- Notifications Bell Button -->
      <button
        type="button"
        data-notif-bell
        @click="$emit('open-messages', $event)"
        class="relative w-[28px] h-[28px] rounded border border-noc-border bg-noc-void text-noc-sub hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer inline-flex items-center justify-center shrink-0"
        title="Notifications"
        aria-label="Notifications"
      >
        <Bell :size="14" :stroke-width="2" />
        <span
          v-if="unreadMessageCount > 0"
          class="absolute -top-1.5 -right-1.5 min-w-[16px] h-[16px] px-1 rounded-full bg-rose-500 text-white text-[9px] font-bold flex items-center justify-center leading-none"
        >
          {{ unreadMessageCount > 99 ? '99+' : unreadMessageCount }}
        </span>
      </button>

      <!-- NOC Wallboard Fullscreen Toggle (Dashboard) -->
      <button
        v-if="activeTab === 'dashboard'"
        type="button"
        @click="toggleFullscreen"
        class="w-[28px] h-[28px] rounded border border-noc-border bg-noc-void text-noc-sub hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer inline-flex items-center justify-center shrink-0"
        :class="{ 'noc-accent-active': isFullscreen }"
        :title="isFullscreen ? 'Exit fullscreen' : 'Fullscreen'"
        :aria-label="isFullscreen ? 'Exit fullscreen' : 'Fullscreen'"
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
    class="fixed inset-0 z-50 bg-black/75 md:hidden flex"
    @click.self="mobileMenuOpen = false"
  >
    <div class="w-64 bg-noc-surface border-r border-noc-border h-full p-4 flex flex-col gap-2 text-xs shadow-lg">
      <div class="flex items-center justify-between pb-3 border-b border-noc-border mb-1">
        <span class="font-bold text-noc-text">{{ t('app_name') }}</span>
        <button type="button" @click="mobileMenuOpen = false" class="p-1 text-noc-muted hover:text-noc-text cursor-pointer" title="Close" aria-label="Close">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>
      <button
        v-for="item in navItems"
        :key="item.id"
        type="button"
        @click="$emit('nav', item.id); mobileMenuOpen = false"
        :class="[
          'w-full text-left px-3 py-2 rounded border transition cursor-pointer font-semibold',
          activeTab === item.id
            ? 'noc-accent-active'
            : 'text-noc-sub border-transparent hover:bg-noc-card-hover'
        ]"
      >
        {{ item.label }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { Bell } from 'lucide-vue-next'
import { useI18n } from '../i18n'
import { useControlPlaneStore } from '../stores/controlPlane'
import { getVisibleNavItems } from '../config/navigation'
import NavbarUserMenu from './NavbarUserMenu.vue'
import NavbarClockPopover from './common/NavbarClockPopover.vue'

const props = defineProps({
  activeTab: String,
  serverCount: Number,
  problemCount: Number,
  sshAlertCount: Number,
  unreadMessageCount: Number,
  user: Object,
})

defineEmits(['nav', 'logout', 'login-click', 'open-theme', 'open-messages'])

const { t } = useI18n()
const controlPlane = useControlPlaneStore()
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

const navItems = computed(() =>
  getVisibleNavItems(props.user).map((item) => ({
    id: item.id,
    label: t(item.labelKey),
  }))
)
</script>
