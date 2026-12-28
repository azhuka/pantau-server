<template>
  <NocModal
    :open="state.isOpen"
    :title="state.title"
    :variant="modalVariant"
    size="md"
    z-index-class="z-[100050]"
    @close="cancel"
  >
    <form id="noc-confirm-form" @submit.prevent="accept" class="space-y-4">
      <p class="text-noc-sub leading-relaxed whitespace-pre-line">{{ state.message }}</p>

      <div v-if="state.requirePassword">
        <label class="block text-noc-muted font-bold mb-1.5">{{ state.passwordLabel }}</label>
        <input
          ref="pwdInput"
          v-model="passwordVal"
          type="password"
          required
          :placeholder="state.passwordPlaceholder"
          class="w-full px-3 py-2 bg-noc-void border border-noc-border-strong rounded text-noc-text focus:outline-none focus:border-noc-accent"
        />
      </div>
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="cancel">
        {{ state.cancelText }}
      </NocButton>
      <NocButton type="submit" form="noc-confirm-form" :variant="buttonVariant">
        {{ state.confirmText }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { useConfirmState, resolveConfirm } from '../../utils/useToast'
import NocModal from './NocModal.vue'
import NocButton from './NocButton.vue'

const state = useConfirmState()
const passwordVal = ref('')
const pwdInput = ref(null)

watch(() => state.value.isOpen, async (open) => {
  passwordVal.value = ''
  if (open && state.value.requirePassword) {
    await nextTick()
    pwdInput.value?.focus()
  }
})

const modalVariant = computed(() => {
  if (state.value.variant === 'danger') return 'danger'
  if (state.value.variant === 'warning') return 'warning'
  return 'default'
})

const buttonVariant = computed(() => {
  if (state.value.variant === 'danger') return 'danger'
  if (state.value.variant === 'warning') return 'warning'
  return 'primary'
})

function accept() {
  resolveConfirm(state.value.requirePassword ? passwordVal.value : true)
}

function cancel() {
  resolveConfirm(state.value.requirePassword ? null : false)
}
</script>
