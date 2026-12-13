import { ref, computed } from 'vue'
import { confirmAction } from './useToast'
import { copyToClipboard } from './clipboard'

/**
 * Manages UFW firewall status, port rules, and iptables DROP blacklist pagination & actions.
 */
export function useWorkspaceFirewall({ props, emit }) {
  const blockIpInput = ref('')
  const blockCommentInput = ref('')
  const portInput = ref('')
  const portProto = ref('tcp')
  const copiedIp = ref('')
  const rulesPage = ref(1)
  const rulesPageSize = ref(10)
  const blockedPage = ref(1)
  const blockedPageSize = ref(10)

  const isActive = computed(() => String(props.firewallData?.status || '').toLowerCase() === 'active')

  const rawRules = computed(() => {
    const r = props.firewallData?.rules
    if (Array.isArray(r)) return r
    if (typeof r === 'string') { try { const p = JSON.parse(r); return Array.isArray(p) ? p : [] } catch { return [] } }
    return []
  })

  const blockedIps = computed(() => {
    const b = props.firewallData?.blocked_ips
    return Array.isArray(b) ? b : []
  })

  const paginatedRules = computed(() => {
    if (rulesPageSize.value === 'all') return rawRules.value
    const lim = parseInt(rulesPageSize.value, 10) || 10
    return rawRules.value.slice((rulesPage.value - 1) * lim, rulesPage.value * lim)
  })

  const paginatedBlocked = computed(() => {
    if (blockedPageSize.value === 'all') return blockedIps.value
    const lim = parseInt(blockedPageSize.value, 10) || 10
    return blockedIps.value.slice((blockedPage.value - 1) * lim, blockedPage.value * lim)
  })

  async function toggleUfw() {
    const next = isActive.value ? 'firewall_disable' : 'firewall_enable'
    const ok = await confirmAction({
      title: isActive.value ? 'Disable UFW Firewall' : 'Enable UFW Firewall',
      message: isActive.value
        ? 'Disable UFW firewall on target host? Inbound ports will become unfiltered.'
        : 'Enable UFW firewall? SSH (22) and Pantau management port (8400) will be auto-allowed.',
      confirmText: isActive.value ? 'Disable Firewall' : 'Enable Firewall',
      variant: isActive.value ? 'danger' : 'primary',
    })
    if (ok) emit('firewall-action', { action: next, params: {} })
  }

  async function submitPortRule(rule) {
    const p = Number(portInput.value)
    if (!Number.isInteger(p) || p < 1 || p > 65535) return
    const portSpec = `${p}/${portProto.value}`
    const isDeny = rule === 'deny'
    const ok = await confirmAction({
      title: isDeny ? 'Block Port (Firewall)' : 'Allow Port (Firewall)',
      message: `${isDeny ? 'Block' : 'Allow'} traffic on port '${portSpec}' via host firewall?`,
      confirmText: isDeny ? 'Block Port' : 'Allow Port',
      variant: isDeny ? 'danger' : 'primary',
    })
    if (!ok) return
    emit('firewall-action', { action: 'firewall_port_rule', params: { port: portSpec, rule } })
    portInput.value = ''
  }

  async function submitBlockIp() {
    const ip = blockIpInput.value.trim()
    if (!ip) return
    const ok = await confirmAction({
      title: 'Block IP Address',
      message: `Add DROP rule for ${ip} to host firewall?`,
      confirmText: 'Block IP',
      variant: 'danger',
    })
    if (!ok) return
    emit('firewall-action', { action: 'block_ip', params: { ip, ips: [ip], comment: blockCommentInput.value.trim() } })
    blockIpInput.value = ''
    blockCommentInput.value = ''
  }

  async function unblockIp(ip) {
    const ok = await confirmAction({
      title: 'Unblock IP Address',
      message: `Remove DROP rule for ${ip} from host firewall?`,
      confirmText: 'Unblock',
      variant: 'warning',
    })
    if (ok) emit('firewall-action', { action: 'unblock_ip', params: { ip, ips: [ip] } })
  }

  async function copyIp(ip) {
    if (!ip) return
    if (await copyToClipboard(ip)) {
      copiedIp.value = ip
      setTimeout(() => { copiedIp.value = '' }, 1800)
    }
  }

  return {
    blockIpInput, blockCommentInput, portInput, portProto, copiedIp,
    rulesPage, rulesPageSize, blockedPage, blockedPageSize,
    isActive, rawRules, blockedIps, paginatedRules, paginatedBlocked,
    toggleUfw, submitPortRule, submitBlockIp, unblockIp, copyIp,
  }
}
