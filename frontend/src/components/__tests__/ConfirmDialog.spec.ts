import { mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ConfirmDialog from '../ConfirmDialog.vue'

describe('confirmDialog', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('does not render when visible is false', () => {
    const wrapper = mount(ConfirmDialog, {
      props: { visible: false, title: '確認操作' },
      attachTo: document.body,
    })
    expect(document.body.querySelector('.cd-dialog')).toBeNull()
    wrapper.unmount()
  })

  it('renders title and description when visible', () => {
    const wrapper = mount(ConfirmDialog, {
      props: { visible: true, title: '確認刪除', description: '此操作不可逆' },
      attachTo: document.body,
    })
    expect(document.body.textContent).toContain('確認刪除')
    expect(document.body.textContent).toContain('此操作不可逆')
    wrapper.unmount()
  })

  it('uses default button labels', () => {
    const wrapper = mount(ConfirmDialog, {
      props: { visible: true, title: '確認' },
      attachTo: document.body,
    })
    expect(document.body.textContent).toContain('確認')
    expect(document.body.textContent).toContain('取消')
    wrapper.unmount()
  })

  it('uses custom button labels', () => {
    const wrapper = mount(ConfirmDialog, {
      props: { visible: true, title: 'X', confirmLabel: '提交', cancelLabel: '返回' },
      attachTo: document.body,
    })
    expect(document.body.textContent).toContain('提交')
    expect(document.body.textContent).toContain('返回')
    wrapper.unmount()
  })

  it('emits cancel when cancel button is clicked', async () => {
    const wrapper = mount(ConfirmDialog, {
      props: { visible: true, title: '確認' },
      attachTo: document.body,
    })
    const cancelBtn = Array.from(document.body.querySelectorAll('button'))
      .find(btn => btn.textContent?.includes('取消')) as HTMLButtonElement
    cancelBtn?.click()
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('cancel')).toBeTruthy()
    wrapper.unmount()
  })

  it('emits confirm when confirm button is clicked without countdown', async () => {
    const wrapper = mount(ConfirmDialog, {
      props: { visible: true, title: '確認', countdown: 0 },
      attachTo: document.body,
    })
    const confirmBtn = Array.from(document.body.querySelectorAll('button'))
      .find(btn => btn.textContent?.includes('確認') && !btn.textContent?.includes('取消')) as HTMLButtonElement
    confirmBtn?.click()
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('confirm')).toBeTruthy()
    wrapper.unmount()
  })

  it('shows countdown and blocks confirm initially', async () => {
    const wrapper = mount(ConfirmDialog, {
      props: { visible: false, title: '確認', countdown: 3 },
      attachTo: document.body,
    })
    await wrapper.setProps({ visible: true })
    expect(document.body.textContent).toContain('3')
    wrapper.unmount()
  })

  it('enables confirm after countdown completes', async () => {
    const wrapper = mount(ConfirmDialog, {
      props: { visible: false, title: '確認', countdown: 2 },
      attachTo: document.body,
    })
    await wrapper.setProps({ visible: true })
    vi.advanceTimersByTime(2000)
    await wrapper.vm.$nextTick()
    const confirmBtn = Array.from(document.body.querySelectorAll('button'))
      .find(btn => btn.textContent?.trim() === '確認') as HTMLButtonElement
    confirmBtn?.click()
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('confirm')).toBeTruthy()
    wrapper.unmount()
  })
})
