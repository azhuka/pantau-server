import { createApp } from 'vue'
import { createPinia } from 'pinia'
import './style.css'
import './themes/uiStyles.css'
import App from './App.vue'
import router from './router'
import { initTooltipEngine } from './utils/tooltip'

// Apply saved UI style, theme, accent, and density before mount to prevent flash of default theme
const savedUiStyle = localStorage.getItem('pantau_ui_style') || 'default'
const savedTheme = localStorage.getItem('pantau_theme') || 'dark'
const savedAccent = localStorage.getItem('pantau_accent') || 'cyan'
const savedDensity = localStorage.getItem('pantau_density') || 'compact'
document.documentElement.setAttribute('data-ui-style', savedUiStyle)
document.documentElement.setAttribute('data-theme', savedTheme)
document.documentElement.setAttribute('data-accent', savedAccent)
document.documentElement.setAttribute('data-density', savedDensity)

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)
app.mount('#app')
initTooltipEngine()
