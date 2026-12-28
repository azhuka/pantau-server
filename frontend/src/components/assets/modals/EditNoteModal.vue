<template>
  <NocModal
    :open="isOpen"
    :title="t('modal_edit_note_title')"
    :subtitle="server ? server.hostname : ''"
    size="lg"
    z-index-class="z-[20000]"
    @close="$emit('close')"
  >
    <template #icon>
      <svg class="w-4 h-4 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/>
        <polyline points="14 2 14 8 20 8"/>
        <line x1="16" x2="8" y1="13" y2="13"/>
        <line x1="16" x2="8" y1="17" y2="17"/>
        <line x1="10" x2="8" y1="9" y2="9"/>
      </svg>
    </template>

    <form id="edit-note-form" @submit.prevent="saveNote" class="text-left">
      <textarea
        v-model="notesContent"
        rows="8"
        class="w-full p-3 bg-noc-void border border-noc-border rounded text-noc-text focus:outline-none focus:border-noc-accent transition resize-y font-mono text-xs leading-relaxed"
        :placeholder="t('host_note_placeholder')"
      ></textarea>
    </form>

    <template #footer>
      <NocButton variant="secondary" @click="$emit('close')">
        {{ t('btn_cancel') || 'Cancel' }}
      </NocButton>
      <NocButton
        type="submit"
        form="edit-note-form"
        variant="primary"
        :loading="submitting"
        :title="submitting ? 'Saving note...' : (t('btn_save') || 'Save')"
      >
        <svg v-if="submitting" class="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
        </svg>
        <span>{{ t('btn_save') || 'Save' }}</span>
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, watch } from 'vue'
import { useI18n } from '../../../i18n'
import { useToast } from '../../../utils/useToast'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const props = defineProps({
  isOpen: Boolean,
  server: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['close', 'updated'])
const { t } = useI18n()
const toast = useToast()

const submitting = ref(false)
const notesContent = ref('')

watch([() => props.isOpen, () => props.server], ([open, s]) => {
  if (open && s) {
    notesContent.value = s.notes || ''
  }
}, { immediate: true })

async function saveNote() {
  if (!props.server) return
  submitting.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.server.id}/note`, {
      method: 'PUT',
      body: JSON.stringify({ notes: notesContent.value })
    })
    const data = await res.json()
    if (res.ok && data.ok) {
      emit('updated', data.message || 'Note updated')
      emit('close')
    } else {
      toast.error(data.detail || data.error || 'Failed to update note')
    }
  } catch (err) {
    toast.error('Error: ' + err.message)
  } finally {
    submitting.value = false
  }
}
</script>
