<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 flex items-center justify-center p-4 bg-black/75"
      :class="zIndexClass"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
    >
      <div
        class="w-full flex flex-col max-h-[90vh] bg-noc-card border rounded-xl shadow-2xl overflow-hidden text-xs"
        :class="[sizeClass, borderClass]"
      >
        <div class="flex items-center justify-between gap-3 px-4 py-3 bg-noc-surface border-b border-noc-border shrink-0">
          <div class="flex items-center gap-2 min-w-0">
            <slot name="icon" />
            <div class="min-w-0">
              <h2 class="font-bold text-noc-text text-xs tracking-wide truncate">{{ title }}</h2>
              <p v-if="subtitle" class="text-[11px] text-noc-muted truncate mt-0.5">{{ subtitle }}</p>
            </div>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <slot name="header-extra" />
            <button
              type="button"
              class="w-7 h-7 inline-flex items-center justify-center rounded text-noc-muted hover:text-noc-text hover:bg-noc-card-hover transition-colors cursor-pointer"
              :title="closeLabel"
              :aria-label="closeLabel"
              @click="emit('close')"
            >
              <svg
                class="w-4 h-4"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                aria-hidden="true"
              >
                <line x1="18" y1="6" x2="6" y2="18" />
                <line x1="6" y1="6" x2="18" y2="18" />
              </svg>
            </button>
          </div>
        </div>

        <div class="flex-1 overflow-y-auto p-4 text-noc-text">
          <slot />
        </div>

        <div
          v-if="$slots.footer"
          class="flex items-center justify-end gap-2 px-4 py-3 bg-noc-surface border-t border-noc-border shrink-0"
        >
          <slot name="footer" />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useModalEsc } from '../../utils/useModalEsc'

export type NocModalSize = 'sm' | 'md' | 'lg' | 'xl' | '2xl'
export type NocModalVariant = 'default' | 'warning' | 'danger'

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    subtitle?: string
    size?: NocModalSize
    variant?: NocModalVariant
    closeLabel?: string
    zIndexClass?: string
  }>(),
  {
    subtitle: '',
    size: 'md',
    variant: 'default',
    closeLabel: 'Close',
    zIndexClass: 'z-[100040]',
  },
)

const emit = defineEmits<{
  (e: 'close'): void
}>()

const sizeClass = computed(() => {
  switch (props.size) {
    case 'sm':
      return 'max-w-sm'
    case 'lg':
      return 'max-w-2xl'
    case 'xl':
      return 'max-w-4xl'
    case '2xl':
      return 'max-w-6xl'
    default:
      return 'max-w-md'
  }
})

const borderClass = computed(() => {
  if (props.variant === 'danger') return 'border-[var(--status-danger-border)]'
  if (props.variant === 'warning') return 'border-[var(--status-warn-border)]'
  return 'border-noc-border-strong'
})

useModalEsc(
  () => props.open,
  () => emit('close'),
)
</script>
