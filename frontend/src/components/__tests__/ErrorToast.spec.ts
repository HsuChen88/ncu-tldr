import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import ErrorToast from '../ErrorToast.vue'

vi.mock('@vueuse/integrations/useFocusTrap', () => ({
  useFocusTrap: () => ({ activate: vi.fn(), deactivate: vi.fn() }),
}))

describe('errorToast', () => {
  it('does not render when visible is false', () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: false },
      attachTo: document.body,
    })
    expect(document.body.querySelector('.error-toast')).toBeNull()
    wrapper.unmount()
  })

  it('renders when visible is true', () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: true },
      attachTo: document.body,
    })
    expect(document.body.querySelector('.error-toast')).not.toBeNull()
    wrapper.unmount()
  })

  it('shows default title when no title prop provided', () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: true },
      attachTo: document.body,
    })
    expect(document.body.textContent).toContain('哎呀，出了點小狀況')
    wrapper.unmount()
  })

  it('shows custom title when provided', () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: true, title: '自訂錯誤標題' },
      attachTo: document.body,
    })
    expect(document.body.textContent).toContain('自訂錯誤標題')
    wrapper.unmount()
  })

  it('shows custom message when provided', () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: true, message: '自訂錯誤訊息' },
      attachTo: document.body,
    })
    expect(document.body.textContent).toContain('自訂錯誤訊息')
    wrapper.unmount()
  })

  it('emits close when close button is clicked', async () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: true },
      attachTo: document.body,
    })
    const closeBtn = document.body.querySelector('.error-toast__close') as HTMLButtonElement
    closeBtn?.click()
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('close')).toBeTruthy()
    wrapper.unmount()
  })

  it('emits close when report button is clicked', async () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: true },
      attachTo: document.body,
    })
    const reportBtn = document.body.querySelector('.error-toast__report-btn') as HTMLButtonElement
    reportBtn?.click()
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('close')).toBeTruthy()
    wrapper.unmount()
  })
})
