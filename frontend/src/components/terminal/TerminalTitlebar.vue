<script setup>
import { useI18n } from '../../i18n'

const { t } = useI18n()

defineProps({
  hostname: { type: String, default: '' },
  isConnected: { type: Boolean, default: false },
  isFullscreen: { type: Boolean, default: false },
  leaseSeconds: { type: Number, default: 0 },
})

const emit = defineEmits(['request-lock', 'clear', 'toggle-fullscreen', 'request-close'])

function formatLeaseTime(secs) {
  if (secs < 0) secs = 0
  const m = Math.floor(secs / 60)
  const s = secs % 60
  return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0')
}
</script>

<template>
  <div class="terminal-titlebar">
    <!-- Title & Hostname -->
    <div class="terminal-title">
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block shrink-0 mr-1.5">
        <polyline points="4 17 10 11 4 5" />
        <line x1="12" y1="19" x2="20" y2="19" />
      </svg>
      <span class="truncate">{{ t('term_title_default') }} &middot; {{ hostname }}</span>
    </div>

    <!-- Action Badges & Buttons -->
    <div class="terminal-actions shrink-0">
      <!-- Active Session Beacon Banner -->
      <span
        v-if="isConnected"
        id="term-active-banner"
        class="terminal-status-badge font-semibold shrink-0"
        style="color:#86efac; background:rgba(34,197,94,0.15); border:1px solid rgba(34,197,94,0.35); font-size:11px; padding:2px 8px; border-radius:4px"
        :title="t('term_session_active_badge')"
      >
        <span style="display:inline-block; width:6px; height:6px; border-radius:50%; background:#22c55e; margin-right:5px; box-shadow:0 0 6px #22c55e"></span>
        <span class="hidden sm:inline">{{ t('term_session_active_badge') }}</span>
      </span>

      <!-- Lease Countdown Timer Badge -->
      <span
        v-if="leaseSeconds > 0"
        id="term-lease-badge"
        class="terminal-status-badge shrink-0"
        style="color:#facc15; border:1px solid rgba(234,179,8,0.3); background:rgba(234,179,8,0.08); padding:1px 6px; border-radius:4px; font-family:monospace; font-size:11px"
        :title="t('term_lease_tooltip')"
      >
        <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="vertical-align:middle; margin-right:3px">
          <circle cx="12" cy="12" r="10" />
          <polyline points="12 6 12 12 16 14" />
        </svg>
        <span>{{ formatLeaseTime(leaseSeconds) }}</span>
      </span>

      <!-- Lock Button (Red) -->
      <button
        type="button"
        @click="emit('request-lock')"
        class="terminal-btn-icon shrink-0"
        style="color:#ff7b72"
        :title="t('term_lock_tooltip')"
        aria-label="Lock"
      >
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
          <path d="M7 11V7a5 5 0 0 1 10 0v4" />
        </svg>
      </button>

      <!-- Status Dot & Text -->
      <span class="terminal-status-badge shrink-0" :style="{ color: isConnected ? '#3fb950' : '#8b949e' }">
        <span class="t-status-dot" :class="isConnected ? 'active' : 'closed'"></span>
        <span class="hidden md:inline">{{ isConnected ? t('term_status_active') : t('term_status_closed') }}</span>
      </span>

      <!-- Clear Screen Button -->
      <button
        type="button"
        @click="emit('clear')"
        class="terminal-btn-icon shrink-0"
        :title="t('term_clear_tooltip')"
        aria-label="Clear Screen"
      >
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="3 6 5 6 21 6" />
          <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
        </svg>
      </button>

      <!-- Fullscreen Toggle Button -->
      <button
        type="button"
        @click="emit('toggle-fullscreen')"
        class="terminal-btn-icon shrink-0"
        :class="{ 'is-active': isFullscreen }"
        :title="isFullscreen ? t('term_exit_fullscreen_tooltip') : t('term_fullscreen_tooltip')"
        aria-label="Fullscreen"
      >
        <svg v-if="!isFullscreen" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
        </svg>
        <svg v-else width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M8 3v3a2 2 0 0 1-2 2H3m18 0h-3a2 2 0 0 1-2-2V3m0 18v-3a2 2 0 0 1 2-2h3M3 16h3a2 2 0 0 1 2 2v3" />
        </svg>
      </button>

      <!-- Close Button -->
      <button
        type="button"
        @click="emit('request-close')"
        class="terminal-btn-icon shrink-0"
        :title="t('term_close_tooltip')"
        aria-label="Close"
      >
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="18" y1="6" x2="6" y2="18" />
          <line x1="6" y1="6" x2="18" y2="18" />
        </svg>
      </button>
    </div>
  </div>
</template>

<style scoped>
.terminal-titlebar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 12px;
  background: #161b22;
  border-bottom: 1px solid #30363d;
  user-select: none;
  min-width: 0;
}

.terminal-title {
  font-size: 12px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
  color: #c9d1d9;
  display: flex;
  align-items: center;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
  flex: 1 1 auto;
}

.terminal-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.terminal-btn-icon {
  background: #21262d;
  border: 1px solid #30363d;
  color: #c9d1d9;
  font-size: 11px;
  padding: 4px 9px;
  border-radius: 5px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  transition: all 0.15s;
  white-space: nowrap;
  font-family: inherit;
}

.terminal-btn-icon:hover {
  background: #30363d;
  color: #fff;
  border-color: #484f58;
}

.terminal-btn-icon.is-active {
  background: rgba(56, 189, 248, 0.16);
  border-color: rgba(56, 189, 248, 0.45);
  color: #38bdf8;
}

.terminal-status-badge {
  font-size: 11px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}

.t-status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
}

.t-status-dot.active {
  background: #27c93f;
  box-shadow: 0 0 6px rgba(39, 201, 63, 0.6);
}

.t-status-dot.closed {
  background: #ff5f56;
}
</style>
