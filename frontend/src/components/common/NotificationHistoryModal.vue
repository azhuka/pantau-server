<template>
  <NocModal
    :open="isOpen"
    title="Notification & Alert History"
    size="xl"
    z-index-class="z-[65]"
    @close="$emit('close')"
  >
    <template #icon>
      <Bell :size="16" :stroke-width="2" class="text-noc-accent shrink-0" />
    </template>

    <template #header-extra>
      <div class="inline-flex items-center rounded-md border border-noc-border bg-noc-void p-0.5 text-[11px]">
        <button
          v-for="tab in filterTabs"
          :key="tab.id"
          type="button"
          @click="filterMode = tab.id"
          class="px-2 py-0.5 rounded transition cursor-pointer font-medium"
          :class="filterMode === tab.id ? 'bg-noc-accent text-noc-void font-semibold' : 'text-noc-muted hover:text-noc-text'"
        >
          {{ tab.label }}
        </button>
      </div>
      <NocButton
        v-if="canManage && store.unreadMessagesCount > 0"
        variant="secondary"
        @click="store.markAllMessagesRead"
      >
        Mark All Read
      </NocButton>
      <NocButton
        v-if="canManage && store.messages.length > 0"
        variant="danger"
        @click="handleClearAll"
      >
        Clear History
      </NocButton>
    </template>

    <div class="divide-y divide-noc-border/70 -m-4">
      <div v-if="filteredMessages.length === 0" class="py-12 px-4 text-center text-xs text-noc-muted font-mono">
        No notifications in history.
      </div>

      <div
        v-for="m in filteredMessages"
        :key="m.id"
        @click="toggleExpand(m)"
        class="px-4 py-3 cursor-pointer transition hover:bg-noc-card-hover/40"
        :class="!m.is_read ? 'bg-noc-elevated/40' : ''"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="flex items-start gap-2.5 min-w-0 flex-1">
            <span
              class="px-1.5 py-0.5 rounded border text-[10px] font-bold uppercase tracking-wider shrink-0 mt-0.5"
              :class="m.priority === 'important'
                ? 'bg-[var(--status-warn-bg)] border-[var(--status-warn-border)] text-[var(--status-warn-text)]'
                : 'bg-noc-void border-noc-border text-noc-accent'"
            >
              {{ m.priority === 'important' ? 'Important' : 'Info' }}
            </span>

            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2 flex-wrap">
                <span v-if="!m.is_read" class="w-1.5 h-1.5 rounded-full bg-noc-accent shrink-0" title="Unread"></span>
                <span class="text-xs font-bold text-noc-text truncate">
                  {{ m.asset_name }} · {{ m.title }}
                </span>
                <span class="text-[10px] text-noc-muted ml-auto shrink-0 font-mono" :title="formatFullTime(m.created_at)">
                  {{ formatTime(m.created_at) }}
                </span>
              </div>

              <div class="text-[11px] text-noc-muted font-mono mt-1 truncate">
                Status: {{ statusLabel(m.status) }} · {{ assetTypeLabel(m.asset_type) }} · Telegram not configured
              </div>
            </div>
          </div>
        </div>

        <div v-if="expandedId === m.id" class="mt-2.5 pl-2 space-y-2 border-t border-noc-border/50 pt-2.5">
          <p class="text-xs text-noc-sub leading-relaxed whitespace-pre-wrap">{{ m.summary }}</p>
          <p v-if="m.recommendation" class="text-[11px] text-[var(--status-ok-text)] leading-relaxed">
            {{ m.recommendation }}
          </p>

          <div class="flex items-center justify-end gap-2 pt-1">
            <NocButton variant="primary" @click.stop="handleOpenAsset(m)">
              <ExternalLink :size="12" :stroke-width="2" />
              <span>Open</span>
            </NocButton>
            <NocButton v-if="canManage" variant="danger" @click.stop="handleDelete(m.id)">
              <Trash2 :size="12" :stroke-width="2" />
              <span>Delete</span>
            </NocButton>
          </div>
        </div>
      </div>
    </div>
  </NocModal>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { Bell, ExternalLink, Trash2 } from 'lucide-vue-next'
import { useControlPlaneStore } from '../../stores/controlPlane'
import type { OperatorMessageItem } from '../../types/api'
import { parseUtcDate } from '../../utils/formatters'
import { confirmAction } from '../../utils/useToast'
import NocModal from './NocModal.vue'
import NocButton from './NocButton.vue'

defineProps<{ isOpen: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'open-asset', msg: OperatorMessageItem): void
}>()

const store = useControlPlaneStore()
const expandedId = ref<number | null>(null)
const filterMode = ref<'all' | 'important' | 'normal'>('all')

const filterTabs = [
  { id: 'all' as const, label: 'All' },
  { id: 'important' as const, label: 'Important' },
  { id: 'normal' as const, label: 'Info' },
]

const canManage = computed(() => !store.currentUser?.is_viewer)

const filteredMessages = computed(() => {
  if (filterMode.value === 'all') return store.messages
  if (filterMode.value === 'important') return store.messages.filter(m => m.priority === 'important')
  return store.messages.filter(m => m.priority !== 'important')
})

function toggleExpand(m: OperatorMessageItem) {
  expandedId.value = expandedId.value === m.id ? null : m.id
  if (!m.is_read) store.markMessageRead(m.id)
}

function statusLabel(status: OperatorMessageItem['status']): string {
  if (status === 'resolved') return 'Resolved'
  if (status === 'dismissed') return 'Ignored'
  return 'Active'
}

function assetTypeLabel(assetType: OperatorMessageItem['asset_type']): string {
  if (assetType === 'endpoint') return 'Endpoint'
  if (assetType === 'network_device') return 'Network Device'
  return 'Host'
}

function formatTime(isoStr?: string | null): string {
  if (!isoStr) return '-'
  const d = parseUtcDate(isoStr)
  return Number.isNaN(d.getTime()) ? '-' : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

function formatFullTime(isoStr?: string | null): string {
  if (!isoStr) return '-'
  const d = parseUtcDate(isoStr)
  return Number.isNaN(d.getTime()) ? isoStr : d.toLocaleString()
}

function handleOpenAsset(m: OperatorMessageItem) {
  emit('open-asset', m)
  emit('close')
}

async function handleDelete(id: number) {
  await store.deleteMessage(id)
  if (expandedId.value === id) expandedId.value = null
}

async function handleClearAll() {
  const ok = await confirmAction({
    title: 'Clear Notification History',
    message: 'Clear all notifications from history?',
    confirmText: 'Clear',
    variant: 'danger',
  })
  if (ok) {
    await store.clearAllMessages()
    expandedId.value = null
  }
}
</script>
