import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { ref, defineComponent } from 'vue'
import { mount } from '@vue/test-utils'

const apiFetchMock = vi.fn()
const confirmActionMock = vi.fn()
const toastSuccessMock = vi.fn()
const toastErrorMock = vi.fn()
const toastInfoMock = vi.fn()

vi.mock('../api', () => ({
  apiFetch: (...args: unknown[]) => apiFetchMock(...args),
  getAuthHeaders: (extra: Record<string, string> = {}) => ({ Authorization: 'Bearer test', ...extra }),
}))

vi.mock('../useToast', () => ({
  confirmAction: (...args: unknown[]) => confirmActionMock(...args),
  useToast: () => ({
    success: toastSuccessMock,
    error: toastErrorMock,
    info: toastInfoMock,
  }),
}))

vi.mock('../../i18n', () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
}))

vi.mock('../clipboard', () => ({
  copyToClipboard: vi.fn(),
}))

const mockTermWrite = vi.fn()
const mockTermDispose = vi.fn()
const mockTermClear = vi.fn()
const mockTermFocus = vi.fn()

vi.mock('xterm', () => ({
  Terminal: class {
    cols = 80
    rows = 24
    loadAddon() {}
    open() {}
    write(data: string) { mockTermWrite(data) }
    clear() { mockTermClear() }
    focus() { mockTermFocus() }
    dispose() { mockTermDispose() }
    onData() {}
    onResize() {}
    attachCustomKeyEventHandler() {}
    hasSelection() { return false }
    getSelection() { return '' }
    clearSelection() {}
  },
}))

vi.mock('xterm-addon-fit', () => ({
  FitAddon: class {
    fit() {}
  },
}))

import { useFileManagerOps } from '../useFileManagerOps'
import { useWorkspaceActions } from '../useWorkspaceActions'
import { useWorkspaceTerminal } from '../useWorkspaceTerminal'
import ServerWorkspaceModal from '../../components/ServerWorkspaceModal.vue'

describe('useFileManagerOps (strict TS)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('handles clipboard copy/paste and triggers onLeaseExpired on HTTP 423', async () => {
    const currentPath = ref('/var/www')
    const selectedPaths = ref<string[]>([])
    const notify = vi.fn()
    const loadDirectory = vi.fn().mockResolvedValue(undefined)
    const onLeaseExpired = vi.fn()

    const ops = useFileManagerOps({
      props: { server: { id: 10 } },
      currentPath,
      selectedPaths,
      notify,
      loadDirectory,
      onLeaseExpired,
    })

    ops.copyItem({ name: 'app.conf', path: '/etc/app.conf', is_dir: false })
    expect(ops.clipboard.value).toEqual({
      mode: 'copy',
      items: ['/etc/app.conf'],
      sourceDir: '/var/www',
    })

    apiFetchMock.mockResolvedValueOnce({
      status: 200,
      ok: true,
      json: async () => ({ ok: true }),
    })
    await ops.pasteClipboard()
    expect(apiFetchMock).toHaveBeenCalledWith(
      '/api/servers/10/files/copy',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(loadDirectory).toHaveBeenCalledWith('/var/www', false)

    apiFetchMock.mockResolvedValueOnce({ status: 423, ok: false })
    await ops.openEditor({ name: 'app.conf', path: '/etc/app.conf', is_dir: false })
    expect(onLeaseExpired).toHaveBeenCalledTimes(1)
  })
})

describe('useWorkspaceActions (strict TS)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('dispatches confirmed killProcess action and schedules refresh', async () => {
    confirmActionMock.mockResolvedValueOnce(true)
    apiFetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ ok: true, message: 'Signal sent' }),
    })

    const loadServerData = vi.fn()
    const emit = vi.fn()
    const actionBusy = ref(false)
    const currentServerId = ref<number | null>(5)

    const Comp = defineComponent({
      setup() {
        return useWorkspaceActions({
          props: { isOpen: true },
          currentServerId,
          actionBusy,
          loadServerData,
          emit,
          t: (k: string) => k,
        })
      },
      template: '<div />',
    })

    const wrapper = mount(Comp)
    await wrapper.vm.killProcess({ pid: 1234, signal: 'SIGKILL', pname: 'nginx' })

    expect(confirmActionMock).toHaveBeenCalledTimes(1)
    expect(apiFetchMock).toHaveBeenCalledWith(
      '/api/servers/5/actions',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(toastSuccessMock).toHaveBeenCalledWith('Signal sent')

    vi.advanceTimersByTime(2300)
    expect(actionBusy.value).toBe(false)
    wrapper.unmount()
  })
})

describe('useWorkspaceTerminal (strict TS)', () => {
  it('connects WebSocket on mount, emits lease-expired on 4403, and closes cleanly', async () => {
    const instances: MockWs[] = []
    class MockWs {
      static OPEN = 1
      readyState = 1
      onopen: (() => void) | null = null
      onmessage: ((e: MessageEvent) => void) | null = null
      onerror: (() => void) | null = null
      onclose: ((e: CloseEvent) => void) | null = null
      sent: string[] = []
      closed = false
      constructor(_url: string) {
        instances.push(this)
      }
      send(data: string) { this.sent.push(data) }
      close() { this.closed = true }
    }
    vi.stubGlobal('WebSocket', MockWs)

    const emit = vi.fn()
    const Comp = defineComponent({
      setup() {
        const termState = useWorkspaceTerminal({ server: { id: 9 } }, emit)
        return termState
      },
      template: '<div ref="screenRef"><div ref="terminalContainerRef" /></div>',
    })

    const wrapper = mount(Comp)
    await wrapper.vm.$nextTick()
    expect(instances.length).toBe(1)

    instances[0].onopen?.()
    expect(wrapper.vm.isConnected).toBe(true)

    wrapper.vm.closeSession()
    expect(instances[0].sent.some((s) => JSON.parse(s).type === 'close')).toBe(true)

    instances[0].onclose?.({ code: 4403 } as CloseEvent)
    expect(emit).toHaveBeenCalledWith('lease-expired')

    wrapper.unmount()
    expect(mockTermDispose).toHaveBeenCalledTimes(1)
    vi.unstubAllGlobals()
  })
})

describe('ServerWorkspaceModal smoke mount', () => {
  it('mounts cleanly without missing Vue runtime imports', () => {
    apiFetchMock.mockResolvedValue({
      ok: true,
      json: async () => ({ ok: true, server: { id: 1, hostname: 'test-node', ip_address: '127.0.0.1' } }),
    })
    const wrapper = mount(ServerWorkspaceModal, {
      props: {
        isOpen: true,
        isMinimized: false,
        serverId: 1,
        assetsList: [{ id: 1, hostname: 'test-node', ip_address: '127.0.0.1' }],
        currentUser: { id: 1, username: 'admin', is_master_admin: true, permissions: {} },
      },
      global: {
        stubs: {
          Teleport: true,
          AptTaskRunnerModal: true,
          ServerWorkspaceTerminal: true,
          WorkspaceTitlebar: true,
          WorkspaceCommandDeck: true,
          WorkspaceAptBanners: true,
          WorkspaceSubTabsBar: true,
          WorkspaceTabsBody: true,
          WorkspaceChildModals: true,
        },
      },
    })
    expect(wrapper.exists()).toBe(true)
    wrapper.unmount()
  })
})
