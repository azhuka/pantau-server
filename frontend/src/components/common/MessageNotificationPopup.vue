<template>
  <div
    v-if="store.messagePopups.length > 0"
    class="fixed top-14 right-4 z-[70] flex flex-col gap-2 w-80 max-w-[calc(100vw-2rem)] pointer-events-none"
    aria-live="polite"
  >
    <div
      v-for="p in store.messagePopups"
      :key="p.id"
      role="alert"
      @click="openBox(p.id)"
      class="pointer-events-auto flex items-start gap-2.5 px-3.5 py-2.5 rounded-lg border shadow-xl cursor-pointer transition hover:brightness-110"
      :class="p.priority === 'important'
        ? 'bg-rose-950/95 border-rose-500/70 text-rose-100'
        : 'bg-sky-950/95 border-sky-500/70 text-sky-100'"
    >
      <span
        class="mt-0.5 shrink-0"
        :class="p.priority === 'important' ? 'text-rose-400' : 'text-sky-400'"
      >
        <AlertCircle v-if="p.priority === 'important'" :size="18" :stroke-width="2.2" />
        <Mail v-else :size="18" :stroke-width="2" />
      </span>

      <div class="flex-1 min-w-0 text-xs font-medium leading-snug">
        {{ p.label }}
      </div>

      <button
        type="button"
        class="shrink-0 w-5 h-5 rounded flex items-center justify-center opacity-75 hover:opacity-100 hover:bg-black/25 transition cursor-pointer"
        title="Close"
        aria-label="Close"
        @click.stop="store.dismissMessagePopup(p.id)"
      >
        <X :size="14" :stroke-width="2.2" />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { AlertCircle, Mail, X } from 'lucide-vue-next'
import { useControlPlaneStore } from '../../stores/controlPlane'

const store = useControlPlaneStore()

function openBox(popupId: number) {
  store.dismissMessagePopup(popupId)
  store.messageBoxOpen = true
}
</script>
