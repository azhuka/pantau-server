<template>
  <NocModal
    :open="true"
    title="Two-Factor Authentication Setup (2FA)"
    subtitle="Authenticator app (TOTP)"
    size="lg"
    @close="$emit('close')"
  >
    <div class="space-y-4">
      <div v-if="!confirmedCodes" class="space-y-4">
        <div v-if="loadingInit" class="text-center py-8 text-noc-muted flex flex-col items-center gap-2">
          <span class="w-4 h-4 border-2 border-noc-accent border-t-transparent rounded-full animate-spin"></span>
          <span>Generating 2FA secret...</span>
        </div>
        <div v-else-if="initData" class="space-y-4">
          <p class="text-noc-sub text-[11px] leading-relaxed">
            Scan this QR code with your authenticator app:
          </p>

          <div class="flex flex-col sm:flex-row items-center gap-4 p-3 rounded-lg bg-noc-surface border border-noc-border">
            <div v-if="initData?.qr_data_url" class="p-3 bg-white rounded-lg flex-shrink-0 shadow-md">
              <img :src="initData.qr_data_url" alt="2FA QR Code" class="w-32 h-32 block" />
            </div>
            <div class="space-y-2 flex-1 w-full">
              <span class="text-[10px] text-noc-sub block uppercase font-bold tracking-wider">Manual Secret Key:</span>
              <div class="p-2.5 rounded-lg bg-noc-void border border-noc-accent/70 font-mono text-xs sm:text-sm text-noc-accent font-extrabold select-all tracking-widest break-all text-center">
                {{ initData?.formatted_secret || initData?.raw_secret || 'Generating key...' }}
              </div>
              <NocButton variant="secondary" size="md" class="w-full" @click="copySecret">
                {{ copied ? 'Copied to Clipboard' : 'Copy Secret Key' }}
              </NocButton>
            </div>
          </div>

          <form @submit.prevent="handleConfirm" class="space-y-3 pt-2 border-t border-noc-border">
            <div>
              <label class="block text-[11px] font-semibold text-noc-sub uppercase mb-1">
                Current Account Password:
              </label>
              <input
                v-model="currentPassword"
                type="password"
                required
                placeholder="Enter your current password"
                autocomplete="current-password"
                class="w-full bg-noc-void border border-noc-border focus:border-noc-accent rounded px-3 py-2 text-xs text-noc-text focus:outline-none"
              />
            </div>
            <div>
              <label class="block text-[11px] font-semibold text-noc-sub uppercase mb-1">
                Verification code (6 digits):
              </label>
              <input
                v-model="verificationCode"
                type="text"
                required
                maxlength="6"
                pattern="[0-9]{6}"
                placeholder="000000"
                autocomplete="one-time-code"
                class="w-full bg-noc-void border border-noc-border focus:border-noc-accent rounded px-3 py-2 text-center text-xl font-mono tracking-widest text-noc-accent focus:outline-none"
              />
            </div>

            <div v-if="errorMsg" class="p-2.5 rounded bg-[var(--status-danger-bg)] border border-[var(--status-danger-border)] text-[var(--status-danger-text)] text-[11px] leading-relaxed">
              {{ errorMsg }}
            </div>

            <NocButton
              type="submit"
              variant="primary"
              size="md"
              class="w-full"
              :disabled="!currentPassword || verificationCode.length !== 6"
              disabled-reason="Enter your current password and 6-digit verification code"
              :loading="confirming"
            >
              {{ confirming ? 'Verifying...' : 'Verify & Enable 2FA' }}
            </NocButton>
          </form>
        </div>
      </div>

      <div v-else class="space-y-3">
        <div class="p-3 rounded-lg bg-[var(--status-warn-bg)] border border-[var(--status-warn-border)] text-[var(--status-warn-text)]">
          <h4 class="font-bold text-sm flex items-center gap-1.5 mb-1">
            <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>
            <span>2FA Enabled. Save Recovery Codes:</span>
          </h4>
          <p class="text-[11px] leading-relaxed">
            Save these recovery codes in a secure location. Each code can only be used once if you lose access to your device.
          </p>
        </div>

        <div class="grid grid-cols-2 gap-2 p-3 rounded-lg bg-noc-surface border border-noc-border">
          <div
            v-for="(code, idx) in confirmedCodes"
            :key="idx"
            class="p-2 rounded bg-noc-void border border-noc-border text-center font-mono font-bold text-noc-accent text-sm tracking-wider select-all"
          >
            {{ code }}
          </div>
        </div>

        <div class="flex items-center gap-2 pt-2">
          <NocButton variant="secondary" size="md" class="flex-1" @click="copyAllCodes">
            {{ copiedCodes ? 'All Codes Copied' : 'Copy All Codes' }}
          </NocButton>
          <NocButton variant="primary" size="md" class="flex-1" @click="downloadCodes">
            Download (.txt)
          </NocButton>
        </div>
      </div>
    </div>

    <template #footer>
      <NocButton variant="primary" @click="finishSetup">
        {{ confirmedCodes ? 'Done' : 'Cancel' }}
      </NocButton>
    </template>
  </NocModal>
</template>

<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, onMounted } from 'vue'
import { copyToClipboard } from '../../../utils/clipboard'
import NocModal from '../../common/NocModal.vue'
import NocButton from '../../common/NocButton.vue'

const emit = defineEmits(['close', 'enabled'])

const loadingInit = ref(true)
const initData = ref(null)
const currentPassword = ref('')
const verificationCode = ref('')
const confirming = ref(false)
const errorMsg = ref('')
const confirmedCodes = ref(null)
const copied = ref(false)
const copiedCodes = ref(false)

onMounted(async () => {
  try {
    const res = await apiFetch('/api/users/2fa/init', {
      method: 'POST',
    })
    const data = await res.json().catch(() => { throw new Error('Unexpected server response.') })
    if (!res.ok) throw new Error(data.detail || 'Failed to initialize 2FA')
    initData.value = data
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    loadingInit.value = false
  }
})

async function copySecret() {
  const secret = initData.value?.raw_secret || ''
  if (!secret) return
  if (await copyToClipboard(secret)) {
    copied.value = true
    setTimeout(() => { copied.value = false }, 3000)
  }
}

async function handleConfirm() {
  if (!initData.value?.raw_secret) return
  confirming.value = true
  errorMsg.value = ''
  try {
    const res = await apiFetch('/api/users/2fa/confirm', {
      method: 'POST',
      body: JSON.stringify({
        secret: initData.value.raw_secret,
        code: verificationCode.value.trim(),
        current_password: currentPassword.value,
      }),
    })
    let data = {}
    try {
      data = await res.json()
    } catch {
      throw new Error('Unexpected server response.')
    }
    if (!res.ok) throw new Error(data.detail || 'Authentication code is invalid or expired')
    confirmedCodes.value = data.recovery_codes || []
    emit('enabled')
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    confirming.value = false
  }
}

async function copyAllCodes() {
  if (!confirmedCodes.value) return
  const text = confirmedCodes.value.join('\n')
  if (await copyToClipboard(text)) {
    copiedCodes.value = true
    setTimeout(() => { copiedCodes.value = false }, 3000)
  }
}

function downloadCodes() {
  if (!confirmedCodes.value) return
  const text = `PANTAU SERVER 2FA RECOVERY CODES\nTimestamp: ${new Date().toISOString()}\nKeep these codes in a secure location:\n\n` + confirmedCodes.value.join('\n')
  const blob = new Blob([text], { type: 'text/plain' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `pantau_recovery_codes_${Date.now()}.txt`
  a.click()
  URL.revokeObjectURL(url)
}

function finishSetup() {
  emit('close')
}
</script>
