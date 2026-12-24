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

const props = defineProps({ isOpen: Boolean })
const emit = defineEmits(['close'])

const UI_STYLES = [
  { id: 'default', label: 'Default NOC', desc: 'Balanced rounded panels' },
  { id: 'linear', label: 'Linear Minimal', desc: 'Hairline borders, calm elevation' },
  { id: 'patternfly', label: 'PatternFly Enterprise', desc: 'Crisp infrastructure console' },
  { id: 'carbon', label: 'Carbon Dense', desc: 'Sharp precision corners, flat' },
  { id: 'grafana', label: 'Grafana Calm', desc: 'Flat observability panels' },
]

const THEMES = [
  { id: 'dark', label: 'Slate', desc: 'Classic neutral dark', swatches: ['#0b0e14', '#161c28', '#94a3b8'] },
  { id: 'obsidian', label: 'Obsidian OLED', desc: 'Pure high-contrast black', swatches: ['#000000', '#0b0b10', '#e2e8f0'] },
  { id: 'midnight', label: 'Graphite Glass', desc: 'Frosted neutral charcoal', swatches: ['#0d0f14', 'rgba(38, 44, 58, 0.9)', '#cbd5e1'] },
  { id: 'navy', label: 'Deep Space', desc: 'Cool deep navy', swatches: ['#040b1a', '#0c1b38', '#38bdf8'] },
  { id: 'emerald', label: 'Emerald Slate', desc: 'Deep forest charcoal', swatches: ['#07120f', '#11241f', '#34d399'] },
  { id: 'dusk', label: 'Velvet Dusk', desc: 'Warm aubergine plum', swatches: ['#0f0b14', '#1d1628', '#c084fc'] },
  { id: 'carbon', label: 'Amber Carbon', desc: 'Warm bronze espresso', swatches: ['#110e0b', '#221c15', '#fbbf24'] },
  { id: 'light', label: 'Light Mode', desc: 'Bright daytime contrast', swatches: ['#f1f5f9', '#ffffff', '#0284c7'] },
]

const ACCENTS = [
  { id: 'cyan', label: 'Cyan', swatch: '#38bdf8' },
  { id: 'indigo', label: 'Indigo', swatch: '#818cf8' },
  { id: 'emerald', label: 'Emerald', swatch: '#34d399' },
  { id: 'violet', label: 'Violet', swatch: '#c084fc' },
  { id: 'amber', label: 'Amber', swatch: '#fbbf24' },
]

const DENSITIES = [
  { id: 'compact', label: 'Compact', desc: 'Dense rows' },
  { id: 'comfortable', label: 'Comfortable', desc: 'Spacious padding' },
]

const selectedUiStyle = ref(localStorage.getItem('pantau_ui_style') || 'default')
const selectedTheme = ref(localStorage.getItem('pantau_theme') || 'dark')
const selectedAccent = ref(localStorage.getItem('pantau_accent') || 'cyan')
const selectedDensity = ref(localStorage.getItem('pantau_density') || 'compact')

function applyPreferences() {
  localStorage.setItem('pantau_ui_style', selectedUiStyle.value)
  localStorage.setItem('pantau_theme', selectedTheme.value)
  localStorage.setItem('pantau_accent', selectedAccent.value)
  localStorage.setItem('pantau_density', selectedDensity.value)
  document.documentElement.setAttribute('data-ui-style', selectedUiStyle.value)
  document.documentElement.setAttribute('data-theme', selectedTheme.value)
  document.documentElement.setAttribute('data-accent', selectedAccent.value)
  document.documentElement.setAttribute('data-density', selectedDensity.value)
}

function resetDefaults() {
  selectedUiStyle.value = 'default'
  selectedTheme.value = 'dark'
  selectedAccent.value = 'cyan'
  selectedDensity.value = 'compact'
  applyPreferences()
}

useModalEsc(() => props.isOpen, () => emit('close'))
</script>
