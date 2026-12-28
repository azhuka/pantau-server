<template>
  <span
    class="inline-flex items-center gap-1.5 text-[11px] font-semibold leading-none whitespace-nowrap select-none"
    :class="colorClass"
  >
    <span
      v-if="dot"
      class="w-1.5 h-1.5 rounded-full shrink-0 bg-current"
      aria-hidden="true"
    />
    <slot />
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

export type NocBadgeVariant = 'ok' | 'info' | 'warning' | 'critical' | 'danger' | 'neutral'

const props = withDefaults(
  defineProps<{
    variant?: NocBadgeVariant
    dot?: boolean
  }>(),
  {
    variant: 'neutral',
    dot: false,
  },
)

const colorClass = computed(() => {
  switch (props.variant) {
    case 'ok':
      return 'text-[var(--status-ok-text)]'
    case 'info':
      return 'text-[var(--status-info-text)]'
    case 'warning':
      return 'text-[var(--status-warn-text)]'
    case 'critical':
      return 'text-[var(--status-crit-text)]'
    case 'danger':
      return 'text-[var(--status-danger-text)]'
    default:
      return 'text-[var(--status-neutral-text)]'
  }
})
</script>
