<template>
  <div
    v-if="isOpen && problem"
    id="problem-detail-modal"
    class="fixed inset-0 z-[20000] bg-black/85 flex items-center justify-center p-4 select-none"
  >
    <div class="noc-panel rounded-xl max-w-2xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-cyan-500/40">

      <!-- Header -->
      <div class="p-4 border-b border-gray-800 flex items-center justify-between shrink-0 bg-noc-surface">
        <div class="flex items-center gap-2">
          <svg class="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
          </svg>
          <h2 class="text-xs font-bold text-cyan-300 uppercase tracking-wider">{{ t('pdm_title') }}</h2>
        </div>
        <div class="flex items-center gap-2">
          <span v-if="isClosed" class="text-[10px] px-2 py-0.5 rounded font-bold uppercase bg-emerald-950/70 text-emerald-300 border border-emerald-700/60">
            CLOSED
          </span>
          <span class="text-[10px] px-2 py-0.5 rounded font-bold uppercase" :class="sevBadgeClass">
            {{ t(`sev_${(problem.severity || 'info') === 'average' ? 'critical' : (problem.severity || 'info')}`) || ((problem.severity || 'info') === 'average' ? 'CRITICAL' : problem.severity) }}
          </span>
          <button
            type="button"
            class="p-1 text-gray-400 hover:text-white rounded hover:bg-gray-800/70 transition-colors cursor-pointer"
            title="Close"
            aria-label="Close"
            @click="$emit('close')"
          >
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
            </svg>
          </button>
        </div>
      </div>

      <!-- Content Sections -->
      <div class="p-5 overflow-y-auto space-y-4 text-xs flex-1">
        <!-- Target Host & Message -->
        <div class="p-3 rounded-lg bg-cyan-950/20 border border-cyan-900/40">
          <div class="text-[11px] text-gray-400 uppercase font-bold">{{ t('pdm_target_host') }}</div>
          <div class="text-sm font-bold text-cyan-300 mt-0.5">{{ problem.hostname || problem.probe_name || (problem.server_id ? `Server #${problem.server_id}` : 'Endpoint') }}</div>
          <div class="text-xs text-gray-200 mt-1 font-medium leading-relaxed">{{ formatIncidentMessage(problem, locale) }}</div>
          <div v-if="isClosed" class="mt-2 px-2.5 py-1.5 rounded bg-emerald-950/40 border border-emerald-700/50 text-[11px] text-emerald-300 flex items-center justify-between flex-wrap gap-2">
            <span class="font-bold">Incident Closed / Resolved</span>
            <span class="text-emerald-400/90">Resolved at: {{ formatIncidentTime(problem.resolved_at) }}</span>
          </div>
        </div>

        <!-- 1. Root Cause -->
        <div class="space-y-1">
          <div class="text-amber-400 font-bold uppercase text-[11px] flex items-center gap-1.5">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
            <span>{{ t('pdm_root_cause') }}</span>
          </div>
          <p class="text-gray-300 leading-relaxed bg-noc-void p-3 rounded border border-gray-800">{{ rootCauseText }}</p>
          <div v-if="preOfflineSignals.length" class="mt-2 p-2.5 rounded bg-amber-950/30 border border-amber-700/50 text-[11px] text-amber-200 space-y-1">
            <div class="font-bold uppercase text-amber-300 text-[10px]">Pre-Disconnect Telemetry</div>
            <div v-for="(sig, idx) in preOfflineSignals" :key="idx">{{ sig }}</div>
          </div>
        </div>

        <!-- 2. Operational Impact -->
        <div class="space-y-1">
          <div class="text-rose-400 font-bold uppercase text-[11px] flex items-center gap-1.5">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/></svg>
            <span>{{ t('pdm_operational_impact') }}</span>
          </div>
          <p class="text-gray-300 leading-relaxed bg-noc-void p-3 rounded border border-gray-800">{{ impactText }}</p>
        </div>

        <!-- 3. Recommendations & CLI -->
        <div class="space-y-1">
          <div class="text-emerald-400 font-bold uppercase text-[11px] flex items-center gap-1.5">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
            <span>{{ t('pdm_recommendations') }}</span>
          </div>
          <div class="bg-noc-void p-3 rounded border border-gray-800 space-y-2">
            <p class="text-gray-300 leading-relaxed">{{ formatIncidentTip(problem, locale) || recommendationText }}</p>
            <div v-if="cliCommand" class="mt-2">
              <div class="flex items-center justify-between text-[10px] text-gray-500 mb-1">
                <span>{{ t('pdm_cli_label') }}</span>
                <button @click="copyCli" class="text-cyan-400 hover:text-cyan-300 transition cursor-pointer font-bold">
                  {{ copied ? t('pdm_cmd_copied') : t('pdm_copy_cmd') }}
                </button>
              </div>
              <pre class="bg-noc-void p-2 rounded text-cyan-300 border border-cyan-900/60 font-mono text-[11px] overflow-x-auto">{{ cliCommand }}</pre>
            </div>
          </div>
        </div>

        <!-- Technical Telemetry Snapshot -->
        <div class="space-y-1.5">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">
            Technical Telemetry
          </div>
          <div class="bg-noc-void p-3 rounded border border-gray-800 grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-[11px]">
            <div>
              <div class="text-gray-500">Target</div>
              <div class="text-gray-200 font-bold truncate">{{ problem.hostname || problem.probe_name || (problem.server_id ? `Server #${problem.server_id}` : 'Endpoint') }}</div>
            </div>
            <div>
              <div class="text-gray-500">Severity</div>
              <div class="text-gray-200 font-bold uppercase">{{ problem.severity || 'warning' }}</div>
            </div>
            <div>
              <div class="text-gray-500">Incident Key</div>
              <div class="text-cyan-300 font-mono truncate" :title="problem.key">{{ problem.key || '-' }}</div>
            </div>
            <div>
              <div class="text-gray-500">Status</div>
              <div class="font-bold" :class="isClosed ? 'text-emerald-400' : (problem.is_ignored ? 'text-amber-400' : (problem.acknowledged_by ? 'text-emerald-400' : 'text-rose-400'))">
                {{ isClosed ? 'CLOSED' : (problem.is_ignored ? 'IGNORED' : (problem.acknowledged_by ? `ACKNOWLEDGED (${problem.acknowledged_by})` : 'ACTIVE')) }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Actions Footer -->
      <div class="p-4 border-t border-gray-800 flex flex-wrap items-center justify-between gap-2 shrink-0 bg-noc-surface">
        <div class="flex flex-wrap items-center gap-2">
          <button
            v-if="problem.probe_id && !insideWorkspace"
            @click="$emit('open-endpoint-history', problem)"
            class="px-3 py-1.5 rounded bg-gray-800 text-gray-200 hover:bg-gray-700 hover:text-white text-xs font-bold transition cursor-pointer"
            title="Open Endpoint History & Latency Chart"
          >
            Endpoint History
          </button>
          <button
            v-else-if="problem.server_id && !insideWorkspace"
            @click="$emit('open-server', problem.server_id)"
            class="px-3 py-1.5 rounded bg-gray-800 text-gray-200 hover:bg-gray-700 hover:text-white text-xs font-bold transition cursor-pointer"
            :title="t('pdm_btn_open_workspace_tooltip')"
          >
            {{ t('pdm_btn_open_workspace') }}
          </button>

          <button
            v-if="!isViewer && !isClosed && !problem.acknowledged_by && !problem.is_ignored"
            @click="$emit('ack-problem', problem.id)"
            class="px-3 py-1.5 rounded bg-emerald-900/60 border border-emerald-500/40 text-emerald-200 hover:bg-emerald-800/80 text-xs font-bold transition cursor-pointer"
            title="Acknowledge this incident"
          >
            Acknowledge
          </button>

          <button
            v-if="!isViewer && !isClosed && !problem.is_ignored"
            @click="$emit('ignore-problem', problem)"
            class="px-3 py-1.5 rounded bg-amber-900/50 border border-amber-500/40 text-amber-200 hover:bg-amber-800/70 text-xs font-bold transition cursor-pointer"
            title="Ignore this incident temporarily or permanently"
          >
            Ignore Incident
          </button>

          <button
            v-if="!isViewer && !isClosed && isSshProblem"
            @click="$emit('terminate-ssh', problem)"
            class="px-3 py-1.5 rounded bg-rose-900/60 border border-rose-500/40 text-rose-200 hover:bg-rose-800/80 text-xs font-bold transition cursor-pointer"
            title="Terminate this active SSH session"
          >
            Terminate SSH Session
          </button>
        </div>

        <button
          @click="$emit('close')"
          class="px-4 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white text-xs font-bold transition cursor-pointer"
          :title="t('pdm_btn_close_tooltip')"
        >
          {{ t('pdm_btn_close') }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useModalEsc } from '../../utils/useModalEsc'
import { ref, computed } from 'vue'
import { useI18n } from '../../i18n'
import { formatIncidentMessage, formatIncidentRootCause, formatIncidentTip, formatIncidentTime, parseIncidentContext, severityBadgeClass, isViewerUser } from '../../utils/formatters'

const { t, locale } = useI18n()

const props = defineProps({
  isOpen: Boolean,
  problem: { type: Object, default: null },
  currentUser: { type: Object, default: null },
  insideWorkspace: { type: Boolean, default: false }
})

const emit = defineEmits(['close', 'open-server', 'open-endpoint-history', 'ack-problem', 'ignore-problem', 'terminate-ssh'])

const isViewer = computed(() => isViewerUser(props.currentUser))
const isClosed = computed(() => Boolean(props.problem?.resolved_at))

const isSshProblem = computed(() => (props.problem?.key || '').startsWith('ssh_active_session:'))

const copied = ref(false)

const sevBadgeClass = computed(() => severityBadgeClass(props.problem?.severity))

const incidentContext = computed(() => parseIncidentContext(props.problem))
const preOfflineSignals = computed(() => Array.isArray(incidentContext.value.pre_offline_signals) ? incidentContext.value.pre_offline_signals : [])

const rootCauseText = computed(() => formatIncidentRootCause(props.problem))

const impactText = computed(() => {
  if (incidentContext.value.impact) return incidentContext.value.impact
  const k = props.problem?.key || ''
  if (k === 'agent_stale') return 'Host telemetry and remote controls are unavailable until connectivity or pantau-agent recovers.'
  if (k.startsWith('ssh_active_session:')) return 'Risk of unauthorized access if origin IP is unrecognized.'
  if (k === 'failed_logins') return 'Brute-force login attempts may compromise host access if weak credentials exist.'
  if (k.startsWith('service_down:')) return 'Associated services or socket ports are unavailable to clients.'
  if (k.startsWith('oom_kill:')) return 'Critical application processes may have been killed abruptly, causing service interruption.'
  if (k.startsWith('disk_ro:') || k.startsWith('disk_io_error')) return 'Storage write operations fail and applications or databases may corrupt or crash.'
  if (k.includes('disk')) return 'Full storage volumes lead to write failures, database stalls, and crash events.'
  if (k.includes('ram') || k.includes('swap')) return 'Memory exhaustion risks heavy swap thrashing, severe latency, or kernel OOM kills.'
  if (k.includes('cpu')) return 'Sustained CPU saturation slows down request handling and background jobs.'
  if (k.startsWith('fim_anomaly:')) return 'Unexpected file changes in system paths may indicate unauthorized tampering or unreviewed edits.'
  if (k.startsWith('ssl_')) return 'Expired TLS/SSL certificates cause browser and API client connection failures.'
  if (k.startsWith('probe_failed:')) return 'External users or dependent systems cannot reach the monitored endpoint.'
  if (k === 'apt_updates' || k === 'pkg_updates') return 'Unpatched OS packages leave known security vulnerabilities exposed.'
  if (k === 'agent_outdated') return 'Outdated agent may lack latest telemetry collectors or security fixes.'
  return 'May cause performance degradation and infrastructure instability if unmitigated.'
})

const recommendationText = computed(() => {
  if (incidentContext.value.remediation) return incidentContext.value.remediation
  const k = props.problem?.key || ''
  if (k.startsWith('ssh_active_session:')) return 'Verify origin IP and user. If unapproved, terminate active session immediately.'
  if (k.startsWith('service_down:')) return `Restart unit via: sudo systemctl restart ${k.split(':')[1] || 'service'}`
  if (k === 'failed_logins') return 'Review attacking IPs and block persistent offenders via Host Firewall.'
  if (k.startsWith('oom_kill:')) return 'Inspect memory usage trends and increase RAM or limit memory-hungry services.'
  return 'Inspect Host Workspace tabs to locate and resolve the underlying cause.'
})

const cliCommand = computed(() => {
  const k = props.problem?.key || ''
  if (k === 'agent_stale' && incidentContext.value.offline_reason === 'agent_down') {
    return 'sudo systemctl status pantau-agent && sudo journalctl -u pantau-agent -n 30'
  }
  if (k.startsWith('ssh_active_session:')) {
    const parts = k.split(':')
    const tty = (parts[2] || 'pts/0').replace('_', '/')
    return `sudo pkill -9 -t ${tty.replace('pts/', 'pts/')}`
  }
  if (k.startsWith('service_down:')) {
    const sName = k.split(':')[1] || 'service'
    return `sudo systemctl restart ${sName} && sudo systemctl status ${sName}`
  }
  if (k === 'failed_logins') return 'sudo tail -n 50 /var/log/auth.log'
  if (k.startsWith('oom_kill:')) return 'sudo dmesg -T | grep -i -E "oom|killed process" | tail -20'
  if (k.includes('disk')) return 'sudo journalctl --vacuum-size=200M && sudo du -xh --max-depth=2 / | sort -rh | head -15'
  if (k.includes('ram') || k.includes('swap')) return 'sudo ps aux --sort=-%mem | head -10'
  if (k.includes('cpu')) return 'sudo ps aux --sort=-%cpu | head -10'
  return ''
})

function copyCli() {
  if (!cliCommand.value) return
  navigator.clipboard.writeText(cliCommand.value)
  copied.value = true
  setTimeout(() => { copied.value = false }, 2000)
}
useModalEsc(() => props.isOpen && Boolean(props.problem), () => emit('close'))
</script>