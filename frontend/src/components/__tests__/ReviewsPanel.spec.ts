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

/** 熱門度、學期、文字內容三者彼此衝突，才能分辨面板實際套用了哪個排序。 */
const sortFixtures: CourseComment[] = [
  { id: 1, user: '匿名', title: '熱門但沒文字', content: '', date: '2026-01-01', likes: 5, dislikes: 3, semester: '110-1' },
  { id: 2, user: '匿名', title: '最新學期', content: '', date: '2026-01-02', likes: 0, dislikes: 0, semester: '114-2' },
  { id: 3, user: '匿名', title: '有文字內容', content: '課程很棒', date: '2026-01-03', likes: 1, dislikes: 0, semester: '112-1' },
]

function mountPanel(visible = true, reviews: CourseComment[] = []) {
  return mount(ReviewsPanel, {
    props: { visible, reviews, courseId: 1 },
    attachTo: document.body,
  })
}

function renderedTitles(): string[] {
  return Array.from(
    document.body.querySelectorAll('.rvp__list .rc__title'),
    el => el.textContent?.trim() ?? '',
  )
}

function segmentButton(label: string): HTMLButtonElement {
  const button = [...document.body.querySelectorAll('.rvp__segment')].find(
    el => el.textContent?.trim() === label,
  )
  return button as HTMLButtonElement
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

  it('sorts by popularity by default', () => {
    const wrapper = mountPanel(true, sortFixtures)
    expect(renderedTitles()).toEqual(['熱門但沒文字', '有文字內容', '最新學期'])
    wrapper.unmount()
  })

  it('reorders by semester when that basis is selected', async () => {
    const wrapper = mountPanel(true, sortFixtures)

    segmentButton('依開課學期').click()
    await wrapper.vm.$nextTick()

    expect(renderedTitles()).toEqual(['最新學期', '有文字內容', '熱門但沒文字'])
    wrapper.unmount()
  })

  it('lifts reviews with text when the toggle is checked', async () => {
    const wrapper = mountPanel(true, sortFixtures)

    const toggle = document.body.querySelector('.rvp__toggle-input') as HTMLInputElement
    toggle.checked = true
    toggle.dispatchEvent(new Event('change'))
    await wrapper.vm.$nextTick()

    expect(renderedTitles()).toEqual(['有文字內容', '熱門但沒文字', '最新學期'])
    wrapper.unmount()
  })

  it('resets to the default sort after the panel is closed and reopened', async () => {
    const wrapper = mountPanel(true, sortFixtures)

    segmentButton('依開課學期').click()
    await wrapper.vm.$nextTick()

    await wrapper.setProps({ visible: false })
    await wrapper.setProps({ visible: true })

    expect(renderedTitles()).toEqual(['熱門但沒文字', '有文字內容', '最新學期'])
    wrapper.unmount()
  })

  it('hides the sort controls when there is nothing to sort', () => {
    const wrapper = mountPanel(true, [])
    expect(document.body.querySelector('.rvp__sort')).toBeNull()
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
