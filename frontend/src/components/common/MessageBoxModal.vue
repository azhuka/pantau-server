<template>
  <NocModal
    :open="isOpen"
    title="Message Box"
    size="xl"
    z-index-class="z-[65]"
    @close="$emit('close')"
  >
    <template #icon>
      <Mail :size="16" :stroke-width="2" class="text-noc-accent shrink-0" />
    </template>

    <template #header-extra>
      <NocBadge v-if="store.unreadMessagesCount > 0" variant="info" dot>
        {{ store.unreadMessagesCount }} Unread
      </NocBadge>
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
        Clear All
      </NocButton>
    </template>

    <div class="divide-y divide-noc-border/70 -m-4">
      <div v-if="store.messages.length === 0" class="py-12 px-4 text-center text-xs text-noc-muted">
        No messages in the operator message box.
      </div>

      <div
        v-for="m in store.messages"
        :key="m.id"
        @click="toggleExpand(m)"
        class="px-4 py-3 cursor-pointer transition hover:bg-noc-card-hover/40"
        :class="!m.is_read ? 'bg-noc-elevated/40' : ''"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="flex items-start gap-2.5 min-w-0 flex-1">
            <span
              class="mt-0.5 shrink-0"
              :class="m.priority === 'important' ? 'text-[var(--status-danger-text)]' : 'text-noc-accent'"
              :title="m.priority === 'important' ? 'Important' : 'Standard'"
            >
              <AlertCircle v-if="m.priority === 'important'" :size="16" :stroke-width="2.2" />
              <Mail v-else :size="16" :stroke-width="2" />
            </span>

            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2 flex-wrap">
                <span v-if="!m.is_read" class="w-2 h-2 rounded-full bg-noc-accent shrink-0" title="Unread"></span>
                <span class="text-xs font-bold text-noc-accent truncate">{{ m.asset_name }}</span>
                <NocBadge :variant="statusVariant(m.status)" dot class="uppercase">
                  {{ statusLabel(m.status) }}
                </NocBadge>
                <span class="text-[10px] text-noc-muted ml-auto shrink-0 font-mono">
                  {{ formatTimestamp(m.created_at) }}
                </span>
              </div>

              <div
                class="text-xs mt-1"
                :class="[
                  expandedId === m.id ? 'text-noc-text font-semibold whitespace-normal' : 'text-noc-sub truncate',
                  !m.is_read ? 'font-semibold text-noc-text' : ''
                ]"
              >
                {{ m.title }}
              </div>
            </div>
          </div>
        </div>

        <div v-if="expandedId === m.id" class="mt-2.5 pl-6 space-y-2.5 border-t border-noc-border/50 pt-2.5">
          <p class="text-xs text-noc-sub leading-relaxed whitespace-pre-wrap">{{ m.summary }}</p>
          <p v-if="m.recommendation" class="text-[11px] text-[var(--status-ok-text)] leading-relaxed">
            {{ m.recommendation }}
          </p>

          <div class="flex items-center justify-between gap-2 pt-1">
            <span class="text-[10px] uppercase tracking-wider text-noc-muted font-mono">
              {{ assetTypeLabel(m.asset_type) }}
            </span>
            <div class="flex items-center gap-2">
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
    </div>
  </NocModal>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { AlertCircle, ExternalLink, Mail, Trash2 } from 'lucide-vue-next'
import { useControlPlaneStore } from '../../stores/controlPlane'
import type { OperatorMessageItem } from '../../types/api'
import { confirmAction } from '../../utils/useToast'
import NocModal from './NocModal.vue'
import NocButton from './NocButton.vue'
import NocBadge from './NocBadge.vue'

defineProps<{ isOpen: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'open-asset', msg: OperatorMessageItem): void
}>()

const store = useControlPlaneStore()
const expandedId = ref<number | null>(null)
const canManage = computed(() => Boolean(store.currentUser && !store.currentUser.is_viewer))

function toggleExpand(m: OperatorMessageItem) {
  expandedId.value = expandedId.value === m.id ? null : m.id
  if (!m.is_read && canManage.value) store.markMessageRead(m.id)
}

function handleOpenAsset(m: OperatorMessageItem) {
  if (!m.is_read && canManage.value) store.markMessageRead(m.id)
  emit('open-asset', m)
  emit('close')
}

async function handleDelete(id: number) {
  if (expandedId.value === id) expandedId.value = null
  await store.deleteMessage(id)
}

async function handleClearAll() {
  const ok = await confirmAction({
    title: 'Clear Message Box',
    message: 'Delete all messages from the operator message box?',
    confirmText: 'Clear All',
    variant: 'danger',
  })
  if (!ok) return
  expandedId.value = null
  await store.clearAllMessages()
}

function statusLabel(status: string): string {
  if (status === 'dismissed') return 'Dismissed'
  if (status === 'resolved') return 'Resolved'
  return 'Active'
}

function statusVariant(status: string): 'warning' | 'ok' | 'info' {
  if (status === 'dismissed') return 'warning'
  if (status === 'resolved') return 'ok'
  return 'info'
}

function assetTypeLabel(assetType: string): string {
  if (assetType === 'endpoint') return 'Endpoint'
  if (assetType === 'network_device') return 'Network Device'
  return 'Server'
}

function formatTimestamp(iso?: string | null): string {
  if (!iso) return ''
  const d = new Date(iso.endsWith('Z') ? iso : `${iso}Z`)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleString(undefined, { month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}
</script>
