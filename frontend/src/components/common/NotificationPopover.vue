<template>
  <Teleport to="body">
    <div
      v-if="isOpen"
      ref="panelRef"
      role="dialog"
      aria-modal="false"
      aria-label="Server & Incident Notifications"
      :style="popoverStyle"
      class="fixed z-[65] bg-noc-surface border border-noc-border-strong rounded-lg shadow-2xl overflow-hidden flex flex-col select-none"
    >
      <!-- Header -->
      <div class="flex items-start justify-between gap-2 px-3.5 py-2.5 border-b border-noc-border bg-noc-elevated/90">
        <div class="min-w-0">
          <div class="text-xs font-bold text-noc-text tracking-wide">Server &amp; Incident Notifications</div>
          <div class="text-[11px] text-noc-muted mt-0.5">
            {{ store.unreadMessagesCount > 0 ? `${store.unreadMessagesCount} unread notifications` : 'All notifications read' }}
          </div>
        </div>
        <div class="flex items-center gap-1.5 shrink-0">
          <button
            v-if="canManage && store.unreadMessagesCount > 0"
            type="button"
            @click="store.markAllMessagesRead"
            class="px-2 py-0.5 text-[10px] font-semibold rounded border border-noc-border bg-noc-void text-noc-accent hover:border-noc-border-strong transition cursor-pointer"
          >
            Mark Read
          </button>
          <button
            type="button"
            @click="$emit('close')"
            class="w-6 h-6 inline-flex items-center justify-center rounded border border-noc-border bg-noc-void text-noc-muted hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer"
            title="Close"
            aria-label="Close"
          >
            <X :size="12" :stroke-width="2.2" />
          </button>
        </div>
      </div>

      <!-- Local Web Alert Sound Strip -->
      <div class="flex items-center justify-between gap-2 px-3.5 py-2 border-b border-noc-border/80 bg-noc-void/50 text-xs">
        <div class="flex items-center gap-2 min-w-0 text-noc-sub">
          <Volume2 v-if="soundEnabled" :size="14" :stroke-width="2" class="text-[var(--status-ok-text)] shrink-0" />
          <VolumeX v-else :size="14" :stroke-width="2" class="text-noc-muted shrink-0" />
          <span class="truncate text-[11px] font-medium">Local Web Alert Sound</span>
        </div>
        <div class="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            @click="playNotificationSound('important')"
            class="px-2 py-0.5 text-[11px] font-medium rounded border border-noc-border bg-noc-surface text-noc-sub hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer"
            title="Play test alert tone"
          >
            Test
          </button>
          <button
            type="button"
            @click="toggleSound"
            class="px-2 py-0.5 text-[11px] font-semibold rounded border transition cursor-pointer"
            :class="soundEnabled
              ? 'border-[var(--status-ok-border)] bg-[var(--status-ok-bg)] text-[var(--status-ok-text)]'
              : 'border-noc-border bg-noc-surface text-noc-muted hover:text-noc-text'"
          >
            {{ soundEnabled ? 'Active' : 'Muted' }}
          </button>
        </div>
      </div>

      <!-- Recent Notifications -->
      <div class="divide-y divide-noc-border/60 overflow-y-auto max-h-[340px]">
        <div v-if="recentMessages.length === 0" class="py-8 px-4 text-center text-xs text-noc-muted font-mono">
          No notifications.
        </div>

        <button
          v-for="m in recentMessages"
          :key="m.id"
          type="button"
          @click="handleItemClick(m)"
          class="w-full text-left px-3.5 py-2.5 flex items-start gap-2.5 transition hover:bg-noc-card-hover/50 cursor-pointer"
          :class="!m.is_read ? 'bg-noc-elevated/35' : ''"
        >
          <span
            class="w-7 h-7 rounded-md border flex items-center justify-center shrink-0 mt-0.5"
            :class="m.priority === 'important'
              ? 'bg-[var(--status-warn-bg)] border-[var(--status-warn-border)] text-[var(--status-warn-text)]'
              : 'bg-noc-void border-noc-border text-noc-accent'"
          >
            <AlertTriangle v-if="m.priority === 'important'" :size="14" :stroke-width="2" />
            <Terminal v-else :size="14" :stroke-width="2" />
          </span>

          <div class="min-w-0 flex-1">
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-1.5 min-w-0">
                <span v-if="!m.is_read" class="w-1.5 h-1.5 rounded-full bg-noc-accent shrink-0"></span>
                <span class="text-xs font-bold text-noc-text truncate">{{ m.asset_name }}</span>
              </div>
              <span class="text-[10px] text-noc-muted font-mono shrink-0">{{ formatTime(m.created_at) }}</span>
            </div>
            <div class="text-[11px] text-noc-sub truncate mt-0.5">{{ m.title }}</div>
            <div class="text-[10px] font-mono text-[var(--status-warn-text)] mt-0.5">
              Telegram not configured
            </div>
          </div>
        </button>
      </div>

      <!-- Footer -->
      <button
        type="button"
        @click="$emit('open-history')"
        class="w-full px-3.5 py-2.5 border-t border-noc-border bg-noc-elevated/70 hover:bg-noc-card-hover text-xs font-semibold text-noc-text flex items-center justify-center gap-1.5 transition cursor-pointer"
      >
        <span>View Notification History</span>
        <ArrowRight :size="13" :stroke-width="2.2" />
      </button>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { AlertTriangle, ArrowRight, Terminal, Volume2, VolumeX, X } from 'lucide-vue-next'
import { useControlPlaneStore } from '../../stores/controlPlane'
import type { OperatorMessageItem } from '../../types/api'
import { parseUtcDate } from '../../utils/formatters'
import { isSoundAlertEnabled, playNotificationSound, setSoundAlertEnabled } from '../../utils/notificationSound'

const props = defineProps<{
  isOpen: boolean
  anchorRect: DOMRect | null
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'open-history'): void
  (e: 'open-asset', msg: OperatorMessageItem): void
}>()

const store = useControlPlaneStore()
const panelRef = ref<HTMLElement | null>(null)
const soundEnabled = ref(isSoundAlertEnabled())

const canManage = computed(() => !store.currentUser?.is_viewer)
const recentMessages = computed(() => store.messages.slice(0, 8))

const popoverStyle = computed(() => {
  const vw = typeof window !== 'undefined' ? window.innerWidth : 1280
  const width = Math.min(380, Math.max(280, vw - 24))
  const rect = props.anchorRect
  let top = 56
  let left = Math.max(12, vw - width - 16)
  if (rect) {
    top = Math.max(12, rect.bottom + 8)
    left = Math.min(vw - width - 12, Math.max(12, rect.right - width))
  }
  return {
    top: `${Math.round(top)}px`,
    left: `${Math.round(left)}px`,
    width: `${Math.round(width)}px`,
  }
})

function toggleSound() {
  soundEnabled.value = !soundEnabled.value
  setSoundAlertEnabled(soundEnabled.value)
}

function formatTime(isoStr?: string | null) {
  if (!isoStr) return '-'
  const d = parseUtcDate(isoStr)
  return Number.isNaN(d.getTime()) ? '-' : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function handleItemClick(m: OperatorMessageItem) {
  if (!m.is_read) store.markMessageRead(m.id)
  emit('open-asset', m)
  emit('close')
}

function handleOutsideClick(e: MouseEvent) {
  if (!props.isOpen) return
  const target = e.target as HTMLElement | null
  if (!target) return
  if (panelRef.value && panelRef.value.contains(target)) return
  if (target.closest('[data-notif-bell]')) return
  emit('close')
}

function handleEsc(e: KeyboardEvent) {
  if (props.isOpen && e.key === 'Escape') emit('close')
}

onMounted(() => {
  window.addEventListener('click', handleOutsideClick)
  window.addEventListener('keydown', handleEsc)
})

onUnmounted(() => {
  window.removeEventListener('click', handleOutsideClick)
  window.removeEventListener('keydown', handleEsc)
})
</script>
