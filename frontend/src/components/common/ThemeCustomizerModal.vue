<template>
  <div
    v-if="isOpen"
    class="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4 text-xs"
  >
    <div class="bg-noc-card border border-noc-border rounded-lg w-full max-w-lg shadow-lg overflow-hidden">
      <div class="px-5 py-3.5 border-b border-noc-border flex items-center justify-between bg-noc-surface">
        <h3 class="text-sm font-semibold text-noc-text">UI Theme &amp; Density</h3>
        <button
          type="button"
          @click="$emit('close')"
          class="p-1 rounded text-noc-muted hover:text-noc-text hover:bg-noc-card-hover cursor-pointer"
          title="Close"
          aria-label="Close"
        >
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>

      <div class="p-5 space-y-5 max-h-[75vh] overflow-y-auto">
        <div>
          <div class="text-[11px] font-bold uppercase text-noc-muted mb-2">UI Design Style</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <button
              v-for="st in UI_STYLES"
              :key="st.id"
              type="button"
              @click="selectedUiStyle = st.id; applyPreferences()"
              :class="[
                'p-2.5 rounded-lg border text-left transition cursor-pointer',
                selectedUiStyle === st.id
                  ? 'noc-accent-active'
                  : 'border-noc-border bg-noc-void text-noc-sub hover:border-noc-border-strong'
              ]"
            >
              <div class="font-semibold">{{ st.label }}</div>
              <div class="text-[11px] opacity-75 mt-0.5">{{ st.desc }}</div>
            </button>
          </div>
        </div>

        <div>
          <div class="text-[11px] font-bold uppercase text-noc-muted mb-2">Color Theme</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <button
              v-for="th in THEMES"
              :key="th.id"
              type="button"
              @click="selectedTheme = th.id; applyPreferences()"
              :class="[
                'p-2.5 rounded-lg border text-left transition cursor-pointer flex items-center justify-between gap-3',
                selectedTheme === th.id
                  ? 'noc-accent-active'
                  : 'border-noc-border bg-noc-void text-noc-sub hover:border-noc-border-strong'
              ]"
            >
              <div class="min-w-0">
                <div class="font-semibold truncate">{{ th.label }}</div>
                <div class="text-[11px] opacity-75 mt-0.5 truncate">{{ th.desc }}</div>
              </div>
              <div class="flex items-center -space-x-1 shrink-0" aria-hidden="true">
                <span
                  v-for="(swatch, idx) in th.swatches"
                  :key="idx"
                  class="w-3.5 h-3.5 rounded-full border border-white/20"
                  :style="{ background: swatch }"
                ></span>
              </div>
            </button>
          </div>
        </div>

        <div>
          <div class="text-[11px] font-bold uppercase text-noc-muted mb-2">Accent Color</div>
          <div class="flex flex-wrap gap-2">
            <button
              v-for="ac in ACCENTS"
              :key="ac.id"
              type="button"
              @click="selectedAccent = ac.id; applyPreferences()"
              :class="[
                'px-3 py-1.5 rounded-md border font-semibold capitalize transition cursor-pointer inline-flex items-center gap-2',
                selectedAccent === ac.id
                  ? 'noc-accent-active'
                  : 'border-noc-border bg-noc-void text-noc-muted hover:text-noc-text hover:border-noc-border-strong'
              ]"
            >
              <span class="w-2.5 h-2.5 rounded-full shrink-0" :style="{ backgroundColor: ac.swatch }"></span>
              <span>{{ ac.label }}</span>
            </button>
          </div>
        </div>

        <div>
          <div class="text-[11px] font-bold uppercase text-noc-muted mb-2">Table Density</div>
          <div class="grid grid-cols-2 gap-2.5">
            <button
              v-for="den in DENSITIES"
              :key="den.id"
              type="button"
              @click="selectedDensity = den.id; applyPreferences()"
              :class="[
                'p-2.5 rounded-lg border text-left transition cursor-pointer',
                selectedDensity === den.id
                  ? 'noc-accent-active'
                  : 'border-noc-border bg-noc-void text-noc-sub hover:border-noc-border-strong'
              ]"
            >
              <div class="font-semibold">{{ den.label }}</div>
              <div class="text-[11px] opacity-75">{{ den.desc }}</div>
            </button>
          </div>
        </div>
      </div>

      <div class="px-5 py-3 border-t border-noc-border bg-noc-surface flex items-center justify-between">
        <button
          type="button"
          @click="resetDefaults"
          class="px-3 py-1.5 rounded-md border border-noc-border text-noc-sub hover:text-noc-text hover:bg-noc-card-hover cursor-pointer"
        >
          Reset Defaults
        </button>
        <button
          type="button"
          @click="$emit('close')"
          class="px-4 py-1.5 rounded-md font-semibold cursor-pointer border noc-accent-active hover:brightness-110 transition"
        >
          Done
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useModalEsc } from '../../utils/useModalEsc'
import {
  ACCENT_OPTIONS as ACCENTS,
  DEFAULT_UI_PREFERENCES,
  DENSITY_OPTIONS as DENSITIES,
  THEME_OPTIONS as THEMES,
  UI_STYLE_OPTIONS as UI_STYLES,
  loadStoredPreferences,
  saveAndApplyPreferences,
} from '../../config/preferences'

const props = defineProps({ isOpen: Boolean })
const emit = defineEmits(['close'])

const initial = loadStoredPreferences()
const selectedUiStyle = ref(initial.uiStyle)
const selectedTheme = ref(initial.theme)
const selectedAccent = ref(initial.accent)
const selectedDensity = ref(initial.density)

function applyPreferences() {
  saveAndApplyPreferences({
    uiStyle: selectedUiStyle.value,
    theme: selectedTheme.value,
    accent: selectedAccent.value,
    density: selectedDensity.value,
  })
}

function resetDefaults() {
  selectedUiStyle.value = DEFAULT_UI_PREFERENCES.uiStyle
  selectedTheme.value = DEFAULT_UI_PREFERENCES.theme
  selectedAccent.value = DEFAULT_UI_PREFERENCES.accent
  selectedDensity.value = DEFAULT_UI_PREFERENCES.density
  applyPreferences()
}

useModalEsc(() => props.isOpen, () => emit('close'))
</script>
