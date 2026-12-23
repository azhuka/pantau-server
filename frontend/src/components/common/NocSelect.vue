<template>
  <div
    ref="rootEl"
    class="relative inline-block text-left"
    :class="fullWidth ? 'w-full' : ''"
    @keydown="onKeydown"
  >
    <button
      ref="triggerEl"
      type="button"
      role="combobox"
      :aria-expanded="isOpen"
      aria-haspopup="listbox"
      :aria-label="ariaLabel || selectedLabel"
      :disabled="disabled"
      :title="disabled ? disabledReason || 'Disabled' : undefined"
      @click="toggleOpen"
      class="flex items-center justify-between gap-2 rounded-md border transition outline-none select-none"
      :class="[
        fullWidth ? 'w-full' : '',
        size === 'md' ? 'px-3 py-1.5 text-xs h-8' : 'px-2.5 py-1 text-xs h-7',
        disabled
          ? 'opacity-[0.38] cursor-not-allowed bg-noc-void border-noc-border text-noc-muted'
          : isOpen
            ? 'bg-noc-void border-noc-accent text-noc-text cursor-pointer'
            : 'bg-noc-void border-noc-border hover:border-noc-border-strong text-noc-text cursor-pointer'
      ]"
    >
      <span class="truncate">{{ selectedLabel }}</span>
      <svg
        class="w-3.5 h-3.5 shrink-0 text-noc-muted transition-transform duration-150"
        :class="isOpen ? 'rotate-180 text-noc-accent' : ''"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        aria-hidden="true"
      >
        <path d="m6 9 6 6 6-6" />
      </svg>
    </button>

    <Teleport to="body">
      <ul
        v-if="isOpen"
        ref="listboxEl"
        role="listbox"
        :style="dropdownStyle"
        class="fixed max-h-60 overflow-y-auto rounded-md border border-noc-border-strong bg-noc-elevated py-1 shadow-xl z-[100020]"
      >
        <li
          v-for="(opt, idx) in options"
          :key="String(opt.value)"
          role="option"
          :aria-selected="opt.value === modelValue"
          :aria-disabled="opt.disabled ? 'true' : undefined"
          @click="selectOption(opt)"
          @mouseenter="highlightedIndex = idx"
          class="px-3 py-1.5 text-xs flex items-center justify-between gap-3 transition-colors"
          :class="[
            opt.disabled
              ? 'opacity-[0.38] cursor-not-allowed text-noc-muted'
              : opt.value === modelValue
                ? 'bg-noc-accent/15 text-noc-accent font-semibold cursor-pointer'
                : idx === highlightedIndex
                  ? 'bg-noc-accent/10 text-noc-text cursor-pointer'
                  : 'text-noc-text hover:bg-noc-accent/10 cursor-pointer'
          ]"
        >
          <span class="truncate">{{ opt.label }}</span>
          <svg
            v-if="opt.value === modelValue"
            class="w-3.5 h-3.5 shrink-0 text-noc-accent"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.5"
            aria-hidden="true"
          >
            <polyline points="20 6 9 17 4 12" />
          </svg>
        </li>
      </ul>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

export interface NocSelectOption {
  value: string | number
  label: string
  disabled?: boolean
}

const props = withDefaults(
  defineProps<{
    modelValue: string | number | null | undefined
    options: NocSelectOption[]
    placeholder?: string
    disabled?: boolean
    disabledReason?: string
    fullWidth?: boolean
    size?: 'sm' | 'md'
    ariaLabel?: string
  }>(),
  {
    placeholder: 'Select...',
    disabled: false,
    disabledReason: '',
    fullWidth: false,
    size: 'sm',
    ariaLabel: '',
  },
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: string | number): void
}>()

const rootEl = ref<HTMLElement | null>(null)
const triggerEl = ref<HTMLElement | null>(null)
const listboxEl = ref<HTMLElement | null>(null)
const isOpen = ref(false)
const highlightedIndex = ref(-1)
const dropdownStyle = ref<Record<string, string>>({})

const selectedLabel = computed(() => {
  const match = props.options.find((o) => o.value === props.modelValue || String(o.value) === String(props.modelValue ?? ''))
  return match ? match.label : props.placeholder
})

function updatePosition() {
  if (!triggerEl.value) return
  const rect = triggerEl.value.getBoundingClientRect()
  const maxWidth = Math.min(320, window.innerWidth - 16)
  const estWidth = Math.min(Math.max(rect.width, 180), maxWidth)
  const left = Math.max(8, Math.min(rect.left, window.innerWidth - estWidth - 8))
  const spaceBelow = window.innerHeight - rect.bottom
  const openUpward = spaceBelow < 248 && rect.top > spaceBelow
  dropdownStyle.value = {
    left: `${left}px`,
    minWidth: `${Math.min(rect.width, maxWidth)}px`,
    maxWidth: `${maxWidth}px`,
    ...(openUpward
      ? { bottom: `${window.innerHeight - rect.top + 4}px` }
      : { top: `${rect.bottom + 4}px` }),
  }
}

function toggleOpen() {
  if (props.disabled) return
  isOpen.value = !isOpen.value
  if (isOpen.value) {
    const currentIdx = props.options.findIndex((o) => o.value === props.modelValue || String(o.value) === String(props.modelValue ?? ''))
    highlightedIndex.value = currentIdx >= 0 ? currentIdx : Math.max(0, props.options.findIndex((o) => !o.disabled))
    updatePosition()
    nextTick(updatePosition)
  }
}

function close() {
  isOpen.value = false
  highlightedIndex.value = -1
}

function selectOption(opt: NocSelectOption) {
  if (opt.disabled || props.disabled) return
  emit('update:modelValue', opt.value)
  close()
}

function onKeydown(e: KeyboardEvent) {
  if (props.disabled) return

  if (!isOpen.value) {
    if (e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowDown') {
      e.preventDefault()
      toggleOpen()
    }
    return
  }

  if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    close()
    return
  }

  if (e.key === 'Tab') {
    close()
    return
  }

  if (e.key === 'ArrowDown') {
    e.preventDefault()
    if (props.options.length === 0) return
    for (let step = 1; step <= props.options.length; step++) {
      const next = (highlightedIndex.value + step) % props.options.length
      if (!props.options[next]?.disabled) {
        highlightedIndex.value = next
        break
      }
    }
    return
  }

  if (e.key === 'ArrowUp') {
    e.preventDefault()
    if (props.options.length === 0) return
    for (let step = 1; step <= props.options.length; step++) {
      const prev = (highlightedIndex.value - step + props.options.length) % props.options.length
      if (!props.options[prev]?.disabled) {
        highlightedIndex.value = prev
        break
      }
    }
    return
  }

  if (e.key === 'Enter' || e.key === ' ') {
    e.preventDefault()
    const opt = props.options[highlightedIndex.value]
    if (opt) selectOption(opt)
  }
}

function handleOutsideClick(e: MouseEvent) {
  if (!isOpen.value) return
  const target = e.target as Node
  if (rootEl.value?.contains(target) || listboxEl.value?.contains(target)) {
    return
  }
  close()
}

function handleViewportChange() {
  if (isOpen.value) updatePosition()
}

function handleEscapeCapture(e: KeyboardEvent) {
  if (isOpen.value && e.key === 'Escape') {
    e.preventDefault()
    e.stopImmediatePropagation()
    close()
  }
}

onMounted(() => {
  document.addEventListener('mousedown', handleOutsideClick)
  // Attach on window capture before useModalEsc so Escape closes the dropdown before its parent modal
  window.addEventListener('keydown', handleEscapeCapture, true)
  window.addEventListener('scroll', handleViewportChange, true)
  window.addEventListener('resize', handleViewportChange)
})

onBeforeUnmount(() => {
  document.removeEventListener('mousedown', handleOutsideClick)
  window.removeEventListener('keydown', handleEscapeCapture, true)
  window.removeEventListener('scroll', handleViewportChange, true)
  window.removeEventListener('resize', handleViewportChange)
})
</script>
