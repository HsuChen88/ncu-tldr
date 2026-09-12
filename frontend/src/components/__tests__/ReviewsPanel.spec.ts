import type { CourseComment } from '@/types'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ReviewsPanel from '../ReviewsPanel.vue'

vi.mock('@/api/likes', () => ({
  reactToReview: vi.fn().mockResolvedValue({ likes: 1, dislikes: 0, userReaction: 'like' }),
}))

const mockReview: CourseComment = {
  id: 1,
  user: '匿名',
  title: '心得標題',
  content: '課程很棒',
  date: '2024-01-15',
  likes: 0,
  dislikes: 0,
}

function mountPanel(visible = true, reviews: CourseComment[] = []) {
  return mount(ReviewsPanel, {
    props: { visible, reviews, courseId: 1 },
    attachTo: document.body,
  })
}

describe('reviewsPanel', () => {
  beforeEach(() => setActivePinia(createPinia()))
  it('does not render when visible is false', () => {
    const wrapper = mountPanel(false)
    expect(document.body.querySelector('.rvp__overlay')).toBeNull()
    wrapper.unmount()
  })

  it('renders panel when visible is true', () => {
    const wrapper = mountPanel(true)
    expect(document.body.querySelector('.rvp__panel')).not.toBeNull()
    wrapper.unmount()
  })

  it('shows empty state when no reviews', () => {
    const wrapper = mountPanel(true, [])
    expect(document.body.textContent).toContain('尚無評價')
    wrapper.unmount()
  })

  it('shows review cards when reviews exist', () => {
    const wrapper = mountPanel(true, [mockReview])
    expect(document.body.textContent).toContain('心得標題')
    wrapper.unmount()
  })

  it('shows panel title', () => {
    const wrapper = mountPanel(true)
    expect(document.body.textContent).toContain('歷史評價')
    wrapper.unmount()
  })

  it('emits close when close button is clicked', async () => {
    const wrapper = mountPanel(true)
    const closeBtn = document.body.querySelector('.rvp__close') as HTMLButtonElement
    closeBtn?.click()
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('close')).toBeTruthy()
    wrapper.unmount()
  })

  it('emits close on Escape keydown on overlay', async () => {
    const wrapper = mount(ReviewsPanel, {
      props: { visible: true, reviews: [], courseId: 1 },
      attachTo: document.body,
    })
    const overlay = document.body.querySelector('.rvp__overlay') as HTMLElement
    overlay?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('close')).toBeTruthy()
    wrapper.unmount()
  })
})
