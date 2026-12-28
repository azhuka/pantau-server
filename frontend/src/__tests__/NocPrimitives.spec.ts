import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import NocButton from '../components/common/NocButton.vue'
import NocBadge from '../components/common/NocBadge.vue'
import NocModal from '../components/common/NocModal.vue'

describe('NocButton', () => {
  it('emits click when enabled', async () => {
    const wrapper = mount(NocButton, {
      slots: { default: 'Save' },
    })
    await wrapper.trigger('click')
    expect(wrapper.emitted('click')).toHaveLength(1)
  })

  it('blocks click and shows disabledReason when disabled', async () => {
    const wrapper = mount(NocButton, {
      props: { disabled: true, disabledReason: 'Proxmox HA protected' },
      slots: { default: 'Power OFF' },
    })
    expect(wrapper.attributes('disabled')).toBeDefined()
    expect(wrapper.attributes('title')).toBe('Proxmox HA protected')
    expect(wrapper.classes()).toContain('cursor-not-allowed')
    await wrapper.trigger('click')
    expect(wrapper.emitted('click')).toBeUndefined()
  })

  it('applies 26x26 sizing for icon tier', () => {
    const wrapper = mount(NocButton, {
      props: { size: 'icon', ariaLabel: 'Refresh' },
    })
    expect(wrapper.classes()).toContain('w-[26px]')
    expect(wrapper.classes()).toContain('h-[26px]')
    expect(wrapper.attributes('aria-label')).toBe('Refresh')
  })
})

describe('NocBadge', () => {
  it('renders severity variant text token and optional dot', () => {
    const wrapper = mount(NocBadge, {
      props: { variant: 'critical', dot: true },
      slots: { default: 'CRITICAL' },
    })
    expect(wrapper.text()).toBe('CRITICAL')
    expect(wrapper.classes()).toContain('text-[var(--status-crit-text)]')
    expect(wrapper.find('span.rounded-full').exists()).toBe(true)
  })
})

describe('NocModal', () => {
  it('does not close on backdrop click', async () => {
    const wrapper = mount(NocModal, {
      props: { open: true, title: 'Server Details' },
      global: { stubs: { teleport: true } },
    })
    await wrapper.find('[role="dialog"]').trigger('click')
    expect(wrapper.emitted('close')).toBeUndefined()
  })

  it('closes on close button click and Escape key', async () => {
    const wrapper = mount(NocModal, {
      props: { open: true, title: 'Server Details' },
      global: { stubs: { teleport: true } },
    })
    await wrapper.find('button[aria-label="Close"]').trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(1)

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(wrapper.emitted('close')).toHaveLength(2)
  })
})
