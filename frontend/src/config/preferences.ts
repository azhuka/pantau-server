export interface UiPreferences {
  uiStyle: string
  theme: string
  accent: string
  density: string
}

export interface PreferenceOption {
  id: string
  label: string
  desc?: string
  swatches?: readonly string[]
  swatch?: string
}

export const PREFERENCE_STORAGE_KEYS: Readonly<Record<keyof UiPreferences, string>> = Object.freeze({
  uiStyle: 'pantau_ui_style',
  theme: 'pantau_theme',
  accent: 'pantau_accent',
  density: 'pantau_density',
})

export const PREFERENCE_DATA_ATTRS: Readonly<Record<keyof UiPreferences, string>> = Object.freeze({
  uiStyle: 'data-ui-style',
  theme: 'data-theme',
  accent: 'data-accent',
  density: 'data-density',
})

export const DEFAULT_UI_PREFERENCES: Readonly<UiPreferences> = Object.freeze({
  uiStyle: 'default',
  theme: 'dark',
  accent: 'cyan',
  density: 'compact',
})

export const UI_STYLE_OPTIONS: readonly PreferenceOption[] = [
  { id: 'default', label: 'Default NOC', desc: 'Balanced rounded panels' },
  { id: 'linear', label: 'Linear Minimal', desc: 'Hairline borders, calm elevation' },
  { id: 'patternfly', label: 'PatternFly Enterprise', desc: 'Crisp infrastructure console' },
  { id: 'carbon', label: 'Carbon Dense', desc: 'Sharp precision corners, flat' },
  { id: 'grafana', label: 'Grafana Calm', desc: 'Flat observability panels' },
]

export const THEME_OPTIONS: readonly PreferenceOption[] = [
  { id: 'dark', label: 'Slate', desc: 'Classic neutral dark', swatches: ['#0b0e14', '#161c28', '#94a3b8'] },
  { id: 'obsidian', label: 'Obsidian OLED', desc: 'Pure high-contrast black', swatches: ['#000000', '#0b0b10', '#e2e8f0'] },
  { id: 'midnight', label: 'Graphite Glass', desc: 'Frosted neutral charcoal', swatches: ['#0d0f14', 'rgba(38, 44, 58, 0.9)', '#cbd5e1'] },
  { id: 'navy', label: 'Deep Space', desc: 'Cool deep navy', swatches: ['#040b1a', '#0c1b38', '#38bdf8'] },
  { id: 'emerald', label: 'Emerald Slate', desc: 'Deep forest charcoal', swatches: ['#07120f', '#11241f', '#34d399'] },
  { id: 'dusk', label: 'Velvet Dusk', desc: 'Warm aubergine plum', swatches: ['#0f0b14', '#1d1628', '#c084fc'] },
  { id: 'carbon', label: 'Amber Carbon', desc: 'Warm bronze espresso', swatches: ['#110e0b', '#221c15', '#fbbf24'] },
  { id: 'light', label: 'Light Mode', desc: 'Bright daytime contrast', swatches: ['#f1f5f9', '#ffffff', '#0284c7'] },
]

export const ACCENT_OPTIONS: readonly PreferenceOption[] = [
  { id: 'cyan', label: 'Cyan', swatch: '#38bdf8' },
  { id: 'indigo', label: 'Indigo', swatch: '#818cf8' },
  { id: 'emerald', label: 'Emerald', swatch: '#34d399' },
  { id: 'violet', label: 'Violet', swatch: '#c084fc' },
  { id: 'amber', label: 'Amber', swatch: '#fbbf24' },
]

export const DENSITY_OPTIONS: readonly PreferenceOption[] = [
  { id: 'compact', label: 'Compact', desc: 'Dense rows' },
  { id: 'comfortable', label: 'Comfortable', desc: 'Spacious padding' },
]

export function loadStoredPreferences(): UiPreferences {
  return {
    uiStyle: localStorage.getItem(PREFERENCE_STORAGE_KEYS.uiStyle) || DEFAULT_UI_PREFERENCES.uiStyle,
    theme: localStorage.getItem(PREFERENCE_STORAGE_KEYS.theme) || DEFAULT_UI_PREFERENCES.theme,
    accent: localStorage.getItem(PREFERENCE_STORAGE_KEYS.accent) || DEFAULT_UI_PREFERENCES.accent,
    density: localStorage.getItem(PREFERENCE_STORAGE_KEYS.density) || DEFAULT_UI_PREFERENCES.density,
  }
}

export function applyPreferencesToDocument(prefs: UiPreferences): void {
  const root = document.documentElement
  root.setAttribute(PREFERENCE_DATA_ATTRS.uiStyle, prefs.uiStyle)
  root.setAttribute(PREFERENCE_DATA_ATTRS.theme, prefs.theme)
  root.setAttribute(PREFERENCE_DATA_ATTRS.accent, prefs.accent)
  root.setAttribute(PREFERENCE_DATA_ATTRS.density, prefs.density)
}

export function saveAndApplyPreferences(prefs: UiPreferences): void {
  localStorage.setItem(PREFERENCE_STORAGE_KEYS.uiStyle, prefs.uiStyle)
  localStorage.setItem(PREFERENCE_STORAGE_KEYS.theme, prefs.theme)
  localStorage.setItem(PREFERENCE_STORAGE_KEYS.accent, prefs.accent)
  localStorage.setItem(PREFERENCE_STORAGE_KEYS.density, prefs.density)
  applyPreferencesToDocument(prefs)
}

export function applyStoredPreferences(): UiPreferences {
  const prefs = loadStoredPreferences()
  applyPreferencesToDocument(prefs)
  return prefs
}
