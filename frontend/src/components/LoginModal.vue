<template>
  <div class="min-h-screen w-full bg-noc-void text-noc-text flex flex-col justify-between p-4 sm:p-6 select-none relative overflow-hidden font-sans">
    <!-- Brand header -->
    <header class="relative z-10 flex items-center justify-between w-full max-w-5xl mx-auto pt-2">
      <div class="flex items-center gap-3">
        <div class="w-8 h-8 rounded-lg bg-noc-surface border border-noc-border flex items-center justify-center text-noc-accent">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
            <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
            <line x1="6" y1="6" x2="6.01" y2="6"/>
            <line x1="6" y1="18" x2="6.01" y2="18"/>
          </svg>
        </div>
        <div>
          <div class="font-bold text-sm tracking-tight text-noc-text flex items-center gap-2">
            <span>{{ t('app_name') }}</span>
            <span v-if="appVersion" class="text-[10px] font-mono font-medium px-1.5 py-0.5 rounded bg-noc-elevated text-noc-sub border border-noc-border">
              v{{ appVersion }}
            </span>
          </div>
          <div class="text-[10px] text-noc-muted tracking-wide uppercase">
            Server Monitoring & Control
          </div>
        </div>
      </div>
    </header>

    <!-- Login card -->
    <div class="relative z-10 w-full max-w-sm mx-auto my-auto py-8">
      <div class="noc-panel rounded-lg p-6 sm:p-7">
        <!-- Brand Icon & Header -->
        <div class="text-center mb-6">
          <div class="w-10 h-10 rounded-md bg-noc-card border border-noc-border flex items-center justify-center text-noc-accent mx-auto mb-3">
            <svg v-if="step === '2fa'" class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
            </svg>
            <svg v-else class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
              <circle cx="12" cy="7" r="4"></circle>
            </svg>
          </div>
          <h2 class="text-base font-semibold text-noc-text">
            {{ step === '2fa' ? t('login_2fa_title') : t('login_title') }}
          </h2>
          <p class="text-xs text-noc-muted mt-1">
            {{ step === '2fa' ? t('login_2fa_subtitle') : t('login_subtitle') }}
          </p>
        </div>

        <!-- Username & Password -->
        <form v-if="step === 'credentials'" @submit.prevent="handleLogin" class="space-y-4">
          <div>
            <label for="login-username" class="block text-xs font-medium text-noc-sub mb-1.5">{{ t('login_username') }}</label>
            <input
              id="login-username"
              v-model="username"
              type="text"
              required
              autofocus
              autocomplete="username"
              class="w-full bg-noc-void border border-noc-border text-noc-text text-sm rounded-md px-3 py-2 focus:outline-none focus:border-noc-accent transition-colors"
            />
          </div>

          <div>
            <label for="login-password" class="block text-xs font-medium text-noc-sub mb-1.5">{{ t('login_password') }}</label>
            <input
              id="login-password"
              v-model="password"
              type="password"
              required
              autocomplete="current-password"
              class="w-full bg-noc-void border border-noc-border text-noc-text text-sm rounded-md px-3 py-2 focus:outline-none focus:border-noc-accent transition-colors"
            />
          </div>

          <div v-if="errorMsg" class="p-2.5 rounded-md border text-xs leading-relaxed bg-[var(--status-danger-bg)] border-[var(--status-danger-border)] text-[var(--status-danger-text)]">
            {{ errorMsg }}
          </div>

          <button
            type="submit"
            :disabled="loading"
            class="w-full py-2 rounded-md bg-cyan-700 hover:bg-cyan-600 text-white font-semibold text-sm transition cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed flex items-center justify-center gap-2 mt-2"
          >
            <svg v-if="loading" class="w-4 h-4 animate-spin text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
            </svg>
            <span>{{ loading ? t('login_verifying') : t('login_button') }}</span>
          </button>
        </form>

        <!-- 2FA / TOTP Challenge -->
        <form v-else-if="step === '2fa'" @submit.prevent="handle2faVerify" class="space-y-4">
          <div>
            <label for="login-2fa-code" class="block text-xs font-medium text-noc-sub mb-1.5">{{ t('login_2fa_label') }}</label>
            <input
              id="login-2fa-code"
              v-model="totpCode"
              type="text"
              required
              maxlength="16"
              autofocus
              autocomplete="one-time-code"
              :placeholder="t('login_2fa_placeholder')"
              class="w-full bg-noc-void border border-noc-border text-noc-text text-center text-lg font-mono tracking-widest rounded-md px-3 py-2 focus:outline-none focus:border-noc-accent transition-colors"
            />
          </div>

          <div v-if="errorMsg" class="p-2.5 rounded-md border text-xs leading-relaxed bg-[var(--status-danger-bg)] border-[var(--status-danger-border)] text-[var(--status-danger-text)]">
            {{ errorMsg }}
          </div>
          <button
            type="submit"
            :disabled="loading || !totpCode.trim()"
            :title="!totpCode.trim() ? 'Enter 6-digit 2FA or recovery code' : undefined"
            class="w-full py-2 rounded-md bg-cyan-700 hover:bg-cyan-600 text-white font-semibold text-sm transition cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed flex items-center justify-center gap-2"
          >
            <svg v-if="loading" class="w-4 h-4 animate-spin text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
            </svg>
            <span>{{ loading ? t('login_verifying') : t('login_2fa_verify_btn') }}</span>
          </button>
          <button
            type="button"
            @click="resetToCredentials"
            class="w-full text-center text-xs text-gray-400 hover:text-cyan-300 cursor-pointer pt-1 transition"
          >
            {{ t('login_2fa_back') }}
          </button>
        </form>
      </div>
    </div>

    <!-- System footer -->
    <footer class="relative z-10 w-full max-w-5xl mx-auto pb-2 flex flex-col sm:flex-row items-center justify-between text-[11px] text-noc-muted gap-2 border-t border-noc-border pt-3">
      <div class="text-noc-sub font-medium">
        Pantau Server
      </div>
      <div>
        Server Monitoring &amp; Control
      </div>
    </footer>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useI18n } from '../i18n'

const emit = defineEmits(['logged-in'])
const { t } = useI18n()
const appVersion = ref('')

onMounted(async () => {
  try {
    const res = await fetch('/api/health', { cache: 'no-store' })
    if (res.ok) {
      const data = await res.json().catch(() => ({}))
      if (data?.version) appVersion.value = data.version
    }
  } catch { /* ignore */ }
})

const step = ref('credentials') // 'credentials' | '2fa'
const username = ref('')
const password = ref('')
const preauthToken = ref('')
const totpCode = ref('')
const loading = ref(false)
const errorMsg = ref('')

async function handleLogin() {
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username: username.value.trim(),
        password: password.value,
      }),
    })
    let data = {}
    try {
      data = await res.json()
    } catch (parseErr) {
      data = { detail: res.statusText || 'Server error (' + res.status + ')' }
    }

    if (res.ok) {
      if (data.requires_2fa) {
        preauthToken.value = data.preauth_token; step.value = '2fa'; totpCode.value = ''; errorMsg.value = ''
      } else if (data.user) {
        emit('logged-in', data.user)
      } else {
        errorMsg.value = data.detail || t('login_invalid')
      }
    } else {
      errorMsg.value = data.detail || t('login_invalid')
    }
  } catch (err) {
    errorMsg.value = t('login_conn_fail') + (err.message || err)
  } finally {
    loading.value = false
  }
}

async function handle2faVerify() {
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await fetch('/api/auth/login-2fa', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        preauth_token: preauthToken.value,
        code: totpCode.value.trim(),
      }),
    })
    let data = {}
    try { data = await res.json() } catch { data = { detail: res.statusText || 'Server error (' + res.status + ')' } }

    if (res.ok && data.user) {
      emit('logged-in', data.user)
    } else {
      errorMsg.value = data.detail || 'Invalid 2FA code'
    }
  } catch (err) {
    errorMsg.value = t('login_conn_fail') + (err.message || err)
  } finally {
    loading.value = false
  }
}

function resetToCredentials() {
  step.value = 'credentials'; totpCode.value = ''; preauthToken.value = ''; errorMsg.value = ''
}
</script>
