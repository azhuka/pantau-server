import { createApp } from 'vue'
import { createPinia } from 'pinia'
import './style.css'
import App from './App.vue'
import router from './router'
import { initTooltipEngine } from './utils/tooltip'
import { applyStoredPreferences } from './config/preferences'

// Apply saved UI style, theme, accent, and density before mount to prevent flash of default theme
applyStoredPreferences()

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)
app.mount('#app')
initTooltipEngine()
