<template>
  <NocModal
    :open="isOpen"
    title="UI Theme & Density"
    size="lg"
    @close="$emit('close')"
  >
    <div class="space-y-5 text-xs">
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

    <template #footer>
      <div class="w-full flex items-center justify-between gap-2">
        <NocButton variant="secondary" @click="resetDefaults">
          Reset Defaults
        </NocButton>
        <NocButton variant="primary" @click="$emit('close')">
          Done
        </NocButton>
      </div>
    </template>
  </NocModal>
</template>

<script setup>
import { ref } from 'vue'
import {
  ACCENT_OPTIONS as ACCENTS,
  DEFAULT_UI_PREFERENCES,
  DENSITY_OPTIONS as DENSITIES,
  THEME_OPTIONS as THEMES,
  UI_STYLE_OPTIONS as UI_STYLES,
  loadStoredPreferences,
  saveAndApplyPreferences,
} from '../../config/preferences'
import NocModal from './NocModal.vue'
import NocButton from './NocButton.vue'

defineProps({ isOpen: Boolean })
defineEmits(['close'])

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
</script>
