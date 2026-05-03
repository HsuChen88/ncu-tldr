import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import TimeSlotButton from '../TimeSlotButton.vue'

describe('timeSlotButton', () => {
  it('renders button', () => {
    const wrapper = mount(TimeSlotButton)
    expect(wrapper.find('button').exists()).toBe(true)
  })

  it('shows label text', () => {
    const wrapper = mount(TimeSlotButton)
    expect(wrapper.text()).toContain('依時段查詢')
  })

  it('does not apply active class by default', () => {
    const wrapper = mount(TimeSlotButton)
    expect(wrapper.find('button').classes()).not.toContain('ts-btn--active')
  })

  it('applies active class when hasActive is true', () => {
    const wrapper = mount(TimeSlotButton, { props: { hasActive: true } })
    expect(wrapper.find('button').classes()).toContain('ts-btn--active')
  })

  it('shows dot indicator when hasActive is true', () => {
    const wrapper = mount(TimeSlotButton, { props: { hasActive: true } })
    expect(wrapper.find('.ts-btn__dot').exists()).toBe(true)
  })

  it('hides dot indicator when hasActive is false', () => {
    const wrapper = mount(TimeSlotButton, { props: { hasActive: false } })
    expect(wrapper.find('.ts-btn__dot').exists()).toBe(false)
  })

  it('emits open event when clicked', async () => {
    const wrapper = mount(TimeSlotButton)
    await wrapper.trigger('click')
    expect(wrapper.emitted('open')).toBeTruthy()
  })

  it('aria-label changes based on hasActive', () => {
    const activeWrapper = mount(TimeSlotButton, { props: { hasActive: true } })
    expect(activeWrapper.find('button').attributes('aria-label')).toBe('依時段查詢（已篩選）')

    const inactiveWrapper = mount(TimeSlotButton, { props: { hasActive: false } })
    expect(inactiveWrapper.find('button').attributes('aria-label')).toBe('依時段查詢')
  })
})
