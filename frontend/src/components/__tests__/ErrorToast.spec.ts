import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ErrorToast from '../ErrorToast.vue'

const submitErrorReport = vi.fn()

vi.mock('@vueuse/integrations/useFocusTrap', () => ({
  useFocusTrap: () => ({ activate: vi.fn(), deactivate: vi.fn() }),
}))

vi.mock('@/api/errorReports', () => ({
  submitErrorReport: (...args: unknown[]) => submitErrorReport(...args),
}))

function reportButton(): HTMLButtonElement {
  return document.body.querySelector('.error-toast__report-btn') as HTMLButtonElement
}

describe('errorToast', () => {
  beforeEach(() => {
    submitErrorReport.mockReset()
    submitErrorReport.mockResolvedValue({ id: 'report-1', errorId: 'abc' })
  })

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

  it('offers an optional description field', () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: true },
      attachTo: document.body,
    })
    expect(document.body.querySelector('.error-toast__textarea')).not.toBeNull()
    wrapper.unmount()
  })

  it('sends the error context and the typed description when reporting', async () => {
    const wrapper = mount(ErrorToast, {
      props: {
        visible: true,
        context: {
          message: 'TypeError: boom',
          errorId: 'e-1',
          stack: 'stack line',
          route: '/course/1',
          apiPath: 'GET /api/v1/courses/1',
          httpStatus: 500,
        },
      },
      attachTo: document.body,
    })

    const textarea = document.body.querySelector('.error-toast__textarea') as HTMLTextAreaElement
    textarea.value = '  按下送出就壞了  '
    textarea.dispatchEvent(new Event('input'))
    await wrapper.vm.$nextTick()

    reportButton().click()
    await flushPromises()

    expect(submitErrorReport).toHaveBeenCalledWith({
      message: 'TypeError: boom',
      errorId: 'e-1',
      stack: 'stack line',
      route: '/course/1',
      apiPath: 'GET /api/v1/courses/1',
      httpStatus: 500,
      userDescription: '按下送出就壞了',
    })
    expect(reportButton().textContent).toContain('已送出')
    wrapper.unmount()
  })

  it('omits an empty description', async () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: true, context: { message: 'boom' } },
      attachTo: document.body,
    })

    reportButton().click()
    await flushPromises()

    expect(submitErrorReport).toHaveBeenCalledWith(
      expect.objectContaining({ message: 'boom', userDescription: undefined }),
    )
    wrapper.unmount()
  })

  it('lets the user retry when submitting the report fails', async () => {
    submitErrorReport.mockRejectedValueOnce(new Error('offline'))
    const wrapper = mount(ErrorToast, {
      props: { visible: true, context: { message: 'boom' } },
      attachTo: document.body,
    })

    reportButton().click()
    await flushPromises()

    expect(reportButton().textContent).toContain('傳送失敗')
    expect(reportButton().disabled).toBe(false)
    expect(wrapper.emitted('close')).toBeFalsy()

    reportButton().click()
    await flushPromises()
    expect(submitErrorReport).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })

  it('does not submit twice after a successful report', async () => {
    const wrapper = mount(ErrorToast, {
      props: { visible: true, context: { message: 'boom' } },
      attachTo: document.body,
    })

    reportButton().click()
    await flushPromises()
    reportButton().click()
    await flushPromises()

    expect(submitErrorReport).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })
})
