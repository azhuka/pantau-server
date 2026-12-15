<template>
  <div
    v-if="isOpen"
    class="fixed inset-0 z-[65] bg-black/70 backdrop-blur-[1px] flex items-center justify-center p-3 sm:p-5"
    role="dialog"
    aria-modal="true"
    aria-label="Message Box"
  >
    <div class="w-full max-w-4xl max-h-[88vh] bg-noc-surface border border-noc-border-strong rounded-xl shadow-2xl flex flex-col overflow-hidden">
      <!-- Header -->
      <div class="px-5 py-3.5 border-b border-noc-border bg-noc-surface flex items-center justify-between gap-3">
        <div class="flex items-center gap-2 min-w-0">
          <Mail :size="16" :stroke-width="2" class="text-noc-accent shrink-0" />
          <h3 class="text-sm font-bold text-noc-text tracking-wide uppercase">Message Box</h3>
          <span
            v-if="store.unreadMessagesCount > 0"
            class="px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-sky-500/20 text-sky-300 border border-sky-500/40"
          >
            {{ store.unreadMessagesCount }} Unread
          </span>
        </div>

        <div class="flex items-center gap-1.5 shrink-0">
          <button
            v-if="canManage && store.unreadMessagesCount > 0"
            type="button"
            @click="store.markAllMessagesRead"
            class="px-2.5 py-1 rounded text-[11px] font-semibold bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-sub hover:text-noc-text transition cursor-pointer"
          >
            Mark All Read
          </button>
          <button
            v-if="canManage && store.messages.length > 0"
            type="button"
            @click="handleClearAll"
            class="px-2.5 py-1 rounded text-[11px] font-semibold bg-noc-void border border-noc-border hover:border-rose-500/60 text-noc-sub hover:text-rose-300 transition cursor-pointer"
          >
            Clear All
          </button>
          <button
            type="button"
            @click="$emit('close')"
            class="w-7 h-7 rounded bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-sub hover:text-noc-text flex items-center justify-center transition cursor-pointer"
            title="Close"
            aria-label="Close"
          >
            <X :size="15" :stroke-width="2" />
          </button>
        </div>
      </div>

      <!-- Body -->
      <div class="flex-1 overflow-y-auto divide-y divide-noc-border/70">
        <div v-if="store.messages.length === 0" class="py-12 px-4 text-center text-xs text-noc-muted">
          No messages in the operator message box.
        </div>

        <div
          v-for="m in store.messages"
          :key="m.id"
          @click="toggleExpand(m)"
          class="px-4 py-3 cursor-pointer transition hover:bg-noc-void/60"
          :class="!m.is_read ? 'bg-noc-elevated/40' : ''"
        >
          <!-- Compact Summary Row -->
          <div class="flex items-start justify-between gap-3">
            <div class="flex items-start gap-2.5 min-w-0 flex-1">
              <span
                class="mt-0.5 shrink-0"
                :class="m.priority === 'important' ? 'text-rose-400' : 'text-sky-400'"
                :title="m.priority === 'important' ? 'Important' : 'Standard'"
              >
                <AlertCircle v-if="m.priority === 'important'" :size="16" :stroke-width="2.2" />
                <Mail v-else :size="16" :stroke-width="2" />
              </span>

              <div class="min-w-0 flex-1">
                <div class="flex items-center gap-2 flex-wrap">
                  <span v-if="!m.is_read" class="w-2 h-2 rounded-full bg-sky-400 shrink-0" title="Unread"></span>
                  <span class="text-xs font-bold text-cyan-300 truncate">{{ m.asset_name }}</span>
                  <span
                    class="text-[10px] px-1.5 py-0.5 rounded font-semibold uppercase border"
                    :class="statusBadgeClass(m.status)"
                  >
                    {{ statusLabel(m.status) }}
                  </span>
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

          <!-- Expanded Detail View -->
          <div v-if="expandedId === m.id" class="mt-2.5 pl-6 space-y-2.5 border-t border-noc-border/50 pt-2.5">
            <p class="text-xs text-noc-sub leading-relaxed whitespace-pre-wrap">{{ m.summary }}</p>
            <p v-if="m.recommendation" class="text-[11px] text-emerald-300/90 leading-relaxed">
              {{ m.recommendation }}
            </p>

            <div class="flex items-center justify-between gap-2 pt-1">
              <span class="text-[10px] uppercase tracking-wider text-noc-muted font-mono">
                {{ assetTypeLabel(m.asset_type) }}
              </span>
              <div class="flex items-center gap-2">
                <button
                  type="button"
                  @click.stop="handleOpenAsset(m)"
                  class="px-2.5 py-1 rounded text-[11px] font-semibold noc-accent-active border hover:brightness-110 transition cursor-pointer inline-flex items-center gap-1"
                >
                  <ExternalLink :size="12" :stroke-width="2" />
                  <span>Open</span>
                </button>
                <button
                  v-if="canManage"
                  type="button"
                  @click.stop="handleDelete(m.id)"
                  class="px-2.5 py-1 rounded text-[11px] font-semibold bg-noc-void border border-noc-border hover:border-rose-500/70 text-noc-sub hover:text-rose-300 transition cursor-pointer inline-flex items-center gap-1"
                >
                  <Trash2 :size="12" :stroke-width="2" />
                  <span>Delete</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { AlertCircle, ExternalLink, Mail, Trash2, X } from 'lucide-vue-next'
import { useControlPlaneStore } from '../../stores/controlPlane'
import type { OperatorMessageItem } from '../../types/api'
import { useModalEsc } from '../../utils/useModalEsc'
import { confirmAction } from '../../utils/useToast'

const props = defineProps<{ isOpen: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'open-asset', msg: OperatorMessageItem): void
}>()

const store = useControlPlaneStore()
const expandedId = ref<number | null>(null)
const canManage = computed(() => Boolean(store.currentUser && !store.currentUser.is_viewer))

useModalEsc(() => props.isOpen, () => emit('close'))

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

function statusBadgeClass(status: string): string {
  if (status === 'dismissed') return 'bg-amber-950/80 text-amber-300 border-amber-700/60'
  if (status === 'resolved') return 'bg-emerald-950/80 text-emerald-300 border-emerald-700/60'
  return 'bg-sky-950/80 text-sky-300 border-sky-700/60'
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
