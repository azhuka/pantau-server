import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import NocSelect from '../components/common/NocSelect.vue'

const options = [
  { value: '', label: 'All Groups' },
  { value: 'Clone', label: 'Clone (4)' },
  { value: 'Produksi', label: 'Produksi (2)' },
  { value: '__none__', label: 'Ungrouped (5)' },
]

function mountSelect(props: {
  modelValue: string | number
  options: { value: string | number; label: string; disabled?: boolean }[]
  disabled?: boolean
  disabledReason?: string
}) {
  return mount(NocSelect, {
    props,
    global: { stubs: { Teleport: true } },
  })
}

describe('NocSelect', () => {
  it('renders selected option label and toggles listbox on click', async () => {
    const wrapper = mountSelect({ modelValue: '', options })

    const trigger = wrapper.get('button[role="combobox"]')
    expect(trigger.text()).toContain('All Groups')
    expect(wrapper.find('ul[role="listbox"]').exists()).toBe(false)

    await trigger.trigger('click')
    const listbox = wrapper.find('ul[role="listbox"]')
    expect(listbox.exists()).toBe(true)

    const items = listbox.findAll('li[role="option"]')
    expect(items).toHaveLength(4)
    expect(items[1].text()).toContain('Clone (4)')
    expect(items[2].text()).toContain('Produksi (2)')
  })

  it('emits update:modelValue and closes when an option is clicked', async () => {
    const wrapper = mountSelect({ modelValue: '', options })

    await wrapper.get('button[role="combobox"]').trigger('click')
    await wrapper.findAll('li[role="option"]')[2].trigger('click')

    expect(wrapper.emitted('update:modelValue')).toEqual([['Produksi']])
    expect(wrapper.find('ul[role="listbox"]').exists()).toBe(false)
  })

  it('supports keyboard navigation and Escape close', async () => {
    const wrapper = mountSelect({ modelValue: '', options })

    const trigger = wrapper.get('button[role="combobox"]')
    await trigger.trigger('keydown', { key: 'ArrowDown' })
    expect(wrapper.find('ul[role="listbox"]').exists()).toBe(true)

    await trigger.trigger('keydown', { key: 'ArrowDown' })
    await trigger.trigger('keydown', { key: 'Enter' })
    expect(wrapper.emitted('update:modelValue')).toEqual([['Clone']])
    expect(wrapper.find('ul[role="listbox"]').exists()).toBe(false)

    await trigger.trigger('keydown', { key: 'Enter' })
    expect(wrapper.find('ul[role="listbox"]').exists()).toBe(true)
    await trigger.trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('ul[role="listbox"]').exists()).toBe(false)
  })

  it('blocks interaction when disabled', async () => {
    const wrapper = mountSelect({ modelValue: '', options, disabled: true, disabledReason: 'Read-only' })

    const trigger = wrapper.get('button[role="combobox"]')
    expect(trigger.attributes('disabled')).toBeDefined()
    expect(trigger.attributes('title')).toBe('Read-only')
    await trigger.trigger('click')
    expect(wrapper.find('ul[role="listbox"]').exists()).toBe(false)
  })
})
