<template>
  <button
    :type="type"
    :disabled="isDisabled"
    :aria-disabled="isDisabled ? 'true' : undefined"
    :aria-label="ariaLabel || undefined"
    :title="computedTitle"
    class="inline-flex items-center justify-center gap-1.5 font-semibold transition-colors outline-none select-none shrink-0"
    :class="[
      sizeClass,
      variantClass,
      isDisabled ? 'opacity-[0.38] cursor-not-allowed' : 'cursor-pointer',
    ]"
    @click="handleClick"
  >
    <slot />
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue'

export type NocButtonVariant = 'primary' | 'secondary' | 'danger' | 'warning' | 'ghost'
export type NocButtonSize = 'sm' | 'md' | 'icon'

const props = withDefaults(
  defineProps<{
    type?: 'button' | 'submit' | 'reset'
    variant?: NocButtonVariant
    size?: NocButtonSize
    disabled?: boolean
    disabledReason?: string
    loading?: boolean
    title?: string
    ariaLabel?: string
  }>(),
  {
    type: 'button',
    variant: 'secondary',
    size: 'sm',
    disabled: false,
    disabledReason: '',
    loading: false,
    title: '',
    ariaLabel: '',
  },
)

const emit = defineEmits<{
  (e: 'click', event: MouseEvent): void
}>()

const isDisabled = computed(() => props.disabled || props.loading)

const computedTitle = computed(() => {
  if (props.disabled && props.disabledReason) return props.disabledReason
  return props.title || undefined
})

const sizeClass = computed(() => {
  if (props.size === 'icon') return 'w-[26px] h-[26px] rounded-[4px] p-0'
  if (props.size === 'md') return 'h-8 px-3.5 rounded-md text-xs'
  return 'h-7 px-2.5 rounded-md text-xs'
})

const variantClass = computed(() => {
  switch (props.variant) {
    case 'primary':
      return isDisabled.value
        ? 'bg-noc-elevated text-noc-muted border border-noc-border'
        : 'bg-noc-accent/20 text-noc-accent border border-noc-accent/50 hover:bg-noc-accent/30'
    case 'danger':
      return isDisabled.value
        ? 'bg-noc-elevated text-noc-muted border border-noc-border'
        : 'bg-[var(--status-danger-bg)] text-[var(--status-danger-text)] border border-[var(--status-danger-border)] hover:brightness-110'
    case 'warning':
      return isDisabled.value
        ? 'bg-noc-elevated text-noc-muted border border-noc-border'
        : 'bg-[var(--status-warn-bg)] text-[var(--status-warn-text)] border border-[var(--status-warn-border)] hover:brightness-110'
    case 'ghost':
      return isDisabled.value
        ? 'bg-transparent text-noc-muted border border-transparent'
        : 'bg-transparent text-noc-sub border border-transparent hover:bg-noc-card-hover hover:text-noc-text'
    default:
      return isDisabled.value
        ? 'bg-noc-elevated text-noc-muted border border-noc-border'
        : 'bg-noc-elevated text-noc-text border border-noc-border hover:border-noc-border-strong hover:bg-noc-card-hover'
  }
})

function handleClick(event: MouseEvent) {
  if (isDisabled.value) {
    event.preventDefault()
    event.stopPropagation()
    return
  }
  emit('click', event)
}
</script>
