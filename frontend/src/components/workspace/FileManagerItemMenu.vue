<script setup>
import { useI18n } from '../../i18n'

const { t } = useI18n()

defineProps({
  item: { type: Object, required: true },
  activeDropdownPath: { type: String, default: null },
  dropdownPositionStyle: { type: Object, default: () => ({}) },
})

const emit = defineEmits([
  'close-dropdown',
  'open-editor',
  'download',
  'open-terminal-at-folder',
  'copy',
  'duplicate',
  'cut',
  'chmod',
  'chown',
  'rename',
  'delete',
])
</script>

<template>
  <Teleport to="body">
    <div
      v-if="activeDropdownPath === item.path"
      class="noc-act-dropdown-menu fixed z-[100005] bg-[#0c1328] border border-cyan-500/50 rounded shadow-2xl py-1 text-xs w-44 font-sans overflow-y-auto scrollbar-thin"
      :style="dropdownPositionStyle"
      @click.stop
    >
      <!-- File Actions -->
      <template v-if="!item.is_dir">
        <button
          type="button"
          @click="emit('open-editor', item); emit('close-dropdown')"
          class="w-full text-left px-3 py-1.5 hover:bg-cyan-950 text-cyan-200 hover:text-white flex items-center gap-2 cursor-pointer"
        >
          <svg class="w-3.5 h-3.5 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>
          </svg>
          <span>{{ t('fm_view_edit') || 'View & Edit' }}</span>
        </button>
        <button
          type="button"
          @click="emit('download', item); emit('close-dropdown')"
          class="w-full text-left px-3 py-1.5 hover:bg-cyan-950 text-gray-200 hover:text-white flex items-center gap-2 cursor-pointer"
        >
          <svg class="w-3.5 h-3.5 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
            <polyline points="7 10 12 15 17 10"/>
            <line x1="12" y1="15" x2="12" y2="3"/>
          </svg>
          <span>{{ t('fm_download') || 'Download' }}</span>
        </button>
        <div class="border-t border-gray-800 my-1"></div>
      </template>

      <!-- Directory-specific Actions: Open in Terminal -->
      <template v-else>
        <button
          type="button"
          @click="emit('open-terminal-at-folder', item); emit('close-dropdown')"
          class="w-full text-left px-3 py-1.5 hover:bg-cyan-950 text-cyan-200 hover:text-white flex items-center gap-2 cursor-pointer"
        >
          <svg class="w-3.5 h-3.5 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="4 17 10 11 4 5"/>
            <line x1="12" y1="19" x2="20" y2="19"/>
          </svg>
          <span>{{ t('fm_open_terminal') || 'Open in Terminal' }}</span>
        </button>
        <div class="border-t border-gray-800 my-1"></div>
      </template>

      <!-- Common Actions (File & Directory) -->
      <button
        type="button"
        @click="emit('copy', item); emit('close-dropdown')"
        class="w-full text-left px-3 py-1.5 hover:bg-cyan-950 text-gray-200 hover:text-white flex items-center gap-2 cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect width="14" height="14" x="8" y="8" rx="2" ry="2"/>
          <path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>
        </svg>
        <span>{{ t('fm_copy') || 'Copy' }}</span>
      </button>
      <button
        type="button"
        @click="emit('duplicate', item); emit('close-dropdown')"
        class="w-full text-left px-3 py-1.5 hover:bg-cyan-950 text-gray-200 hover:text-white flex items-center gap-2 cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M15 12l5 5m-5 0 5-5"/>
          <rect width="12" height="12" x="2" y="2" rx="2"/>
        </svg>
        <span>{{ t('fm_duplicate') || 'Duplicate' }}</span>
      </button>
      <button
        type="button"
        @click="emit('cut', item); emit('close-dropdown')"
        class="w-full text-left px-3 py-1.5 hover:bg-cyan-950 text-gray-200 hover:text-white flex items-center gap-2 cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="6" cy="6" r="3"/>
          <circle cx="6" cy="18" r="3"/>
          <line x1="20" y1="4" x2="8.12" y2="15.88"/>
          <line x1="14.47" y1="14.48" x2="20" y2="20"/>
          <line x1="8.12" y1="8.12" x2="12" y2="12"/>
        </svg>
        <span>{{ t('fm_cut') || 'Cut' }}</span>
      </button>
      <button
        type="button"
        @click="emit('chmod', item); emit('close-dropdown')"
        class="w-full text-left px-3 py-1.5 hover:bg-cyan-950 text-gray-200 hover:text-white flex items-center gap-2 cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
          <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
        </svg>
        <span>{{ t('fm_permissions') || 'Permissions' }}</span>
      </button>
      <button
        type="button"
        @click="emit('chown', item); emit('close-dropdown')"
        class="w-full text-left px-3 py-1.5 hover:bg-cyan-950 text-gray-200 hover:text-white flex items-center gap-2 cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
          <circle cx="12" cy="7" r="4"/>
        </svg>
        <span>Change Owner</span>
      </button>
      <button
        type="button"
        @click="emit('rename', item); emit('close-dropdown')"
        class="w-full text-left px-3 py-1.5 hover:bg-cyan-950 text-gray-200 hover:text-white flex items-center gap-2 cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
          <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
        </svg>
        <span>{{ t('fm_rename') || 'Rename' }}</span>
      </button>
      <div class="border-t border-gray-800 my-1"></div>
      <button
        type="button"
        @click="emit('delete', item); emit('close-dropdown')"
        class="w-full text-left px-3 py-1.5 hover:bg-rose-950/80 text-rose-400 hover:text-rose-200 flex items-center gap-2 cursor-pointer"
      >
        <svg class="w-3.5 h-3.5 text-rose-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="3 6 5 6 21 6"/>
          <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
        </svg>
        <span>{{ t('fm_delete') || 'Delete' }}</span>
      </button>
    </div>
  </Teleport>
</template>
