<script setup>
import { useI18n } from '../../i18n'
import FileManagerItemMenu from './FileManagerItemMenu.vue'

const { t } = useI18n()

defineProps({
  currentPath: { type: String, default: '/' },
  filteredItems: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  searchFilter: { type: String, default: '' },
  isAllSelected: { type: Boolean, default: false },
  isSelected: { type: Function, required: true },
  isCut: { type: Function, required: true },
  activeDropdownPath: { type: String, default: null },
  dropdownPositionStyle: { type: Object, default: () => ({}) },
})

const emit = defineEmits([
  'toggle-select-all',
  'toggle-select',
  'navigate-up',
  'item-click',
  'toggle-dropdown',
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
  <div class="flex-1 overflow-y-auto p-3 select-text">
    <table class="w-full text-left text-xs border-collapse">
      <thead class="border-b border-cyan-500/20 text-gray-400 uppercase font-bold tracking-wider sticky top-0 bg-noc-surface select-none z-10">
        <tr>
          <th class="py-2 px-3 w-8 text-center">
            <input
              type="checkbox"
              :checked="isAllSelected"
              @change="emit('toggle-select-all')"
              class="cursor-pointer accent-cyan-500 rounded"
              title="Select All"
            />
          </th>
          <th class="py-2 px-3">{{ t('fm_col_name') || 'Name' }}</th>
          <th class="py-2 px-3">{{ t('fm_col_size') || 'Size' }}</th>
          <th class="py-2 px-3">{{ t('fm_col_perms') || 'Permissions' }}</th>
          <th class="py-2 px-3">{{ t('fm_col_owner') || 'Owner : Group' }}</th>
          <th class="py-2 px-3">{{ t('fm_col_mtime') || 'Modified' }}</th>
          <th class="py-2 px-3 text-center w-24">{{ t('fm_col_actions') || 'Actions' }}</th>
        </tr>
      </thead>
      <tbody class="divide-y divide-gray-800/40">
        <!-- Row: .. (Parent Directory) when currentPath !== '/' -->
        <tr
          v-if="currentPath !== '/' && currentPath !== ''"
          class="hover:bg-cyan-950/20 transition cursor-pointer"
          @click="emit('navigate-up')"
        >
          <td class="py-2 px-3 text-center text-gray-600">-</td>
          <td colspan="6" class="py-2 px-3 font-semibold text-gray-400 hover:text-cyan-300 flex items-center gap-2">
            <svg class="w-4 h-4 text-cyan-500/70 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/>
            </svg>
            <span>{{ t('fm_parent_dir') || '.. (Parent Directory)' }}</span>
          </td>
        </tr>

        <!-- File and Folder Items -->
        <tr
          v-for="item in filteredItems"
          :key="item.path || item.name"
          class="hover:bg-cyan-950/20 transition group"
          :class="{ 'bg-cyan-950/30': isSelected(item.path), 'opacity-40': isCut(item.path) }"
        >
          <!-- Checkbox -->
          <td class="py-2 px-3 text-center" @click.stop>
            <input
              type="checkbox"
              :checked="isSelected(item.path)"
              @change="emit('toggle-select', item.path)"
              class="cursor-pointer accent-cyan-500 rounded"
            />
          </td>

          <!-- Name & Icon: clicking folder navigates in; clicking file opens editor -->
          <td
            class="py-2 px-3 font-semibold flex items-center gap-2 cursor-pointer"
            @click="emit('item-click', item)"
          >
            <!-- Folder Icon -->
            <svg v-if="item.is_dir" class="w-4 h-4 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/>
            </svg>
            <!-- File Icon -->
            <svg v-else class="w-4 h-4 text-gray-400 shrink-0 group-hover:text-cyan-300 transition" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/>
            </svg>
            <span :class="item.is_dir ? 'text-cyan-300 font-bold' : 'text-gray-200'">{{ item.name }}</span>
          </td>

          <!-- Size -->
          <td class="py-2 px-3 text-gray-300 font-mono text-[11px]">
            {{ item.is_dir ? '—' : (item.size_human || item.size) }}
          </td>

          <!-- Permissions -->
          <td class="py-2 px-3 text-gray-400 font-mono text-[11px]">{{ item.perms }}</td>

          <!-- Owner : Group -->
          <td class="py-2 px-3 text-gray-400 font-mono text-[11px]">{{ item.owner }}</td>

          <!-- Modified Date -->
          <td class="py-2 px-3 text-gray-400 font-mono text-[11px]">{{ item.mtime }}</td>

          <!-- Actions: 3-Dots Dropdown Menu -->
          <td class="py-2 px-3 text-center" @click.stop>
            <div class="relative inline-block text-left noc-act-dropdown">
              <button
                type="button"
                @click.stop="emit('toggle-dropdown', item.path, $event)"
                class="w-7 h-7 inline-flex items-center justify-center rounded text-gray-400 hover:text-cyan-300 hover:bg-cyan-950/80 border border-gray-800/80 hover:border-cyan-500/50 transition cursor-pointer"
                :title="t('fm_col_actions') || 'Actions'"
                aria-label="Actions"
              >
                <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <circle cx="12" cy="12" r="1.5" fill="currentColor"/>
                  <circle cx="19" cy="12" r="1.5" fill="currentColor"/>
                  <circle cx="5" cy="12" r="1.5" fill="currentColor"/>
                </svg>
              </button>

              <FileManagerItemMenu
                :item="item"
                :active-dropdown-path="activeDropdownPath"
                :dropdown-position-style="dropdownPositionStyle"
                @close-dropdown="emit('close-dropdown')"
                @open-editor="emit('open-editor', $event)"
                @download="emit('download', $event)"
                @open-terminal-at-folder="emit('open-terminal-at-folder', $event)"
                @copy="emit('copy', $event)"
                @duplicate="emit('duplicate', $event)"
                @cut="emit('cut', $event)"
                @chmod="emit('chmod', $event)"
                @chown="emit('chown', $event)"
                @rename="emit('rename', $event)"
                @delete="emit('delete', $event)"
              />
            </div>
          </td>
        </tr>

        <!-- Empty / No Items row -->
        <tr v-if="filteredItems.length === 0 && !loading">
          <td colspan="7" class="py-8 text-center text-gray-500 italic">
            {{ searchFilter ? 'No matching files found' : (t('fm_empty_dir') || 'This directory is empty.') }}
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
