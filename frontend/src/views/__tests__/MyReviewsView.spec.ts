import type { CourseComment } from '@/types'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useAuthStore } from '@/stores/useAuthStore'
import MyReviewsView from '../MyReviewsView.vue'

const { getMyReviewsMock } = vi.hoisted(() => ({
  getMyReviewsMock: vi.fn(),
}))

vi.mock('@/api/reviews', () => ({
  getMyReviews: getMyReviewsMock,
  getReviews: vi.fn(),
  createReview: vi.fn(),
  deleteReview: vi.fn().mockResolvedValue(undefined),
}))

function makeReview(overrides: Partial<CourseComment> & { id: number }): CourseComment {
  return {
    user: '匿名',
    title: '修課心得',
    content: '心得內容',
    date: '2026-01-01T00:00:00',
    likes: 0,
    dislikes: 0,
    canDelete: true,
    ...overrides,
  }
}

const myReviews: CourseComment[] = [
  makeReview({ id: 1, courseId: 7, courseName: '資料結構', semester: '114-1', date: '2026-01-01T00:00:00', likes: 1 }),
  makeReview({ id: 2, courseId: 7, courseName: '資料結構', semester: '113-2', date: '2026-03-01T00:00:00', likes: 0 }),
  makeReview({ id: 3, courseId: 9, courseName: '演算法', semester: '114-1', date: '2026-02-01T00:00:00', likes: 5 }),
]

async function mountView() {
  const pinia = createPinia()
  const authStore = useAuthStore(pinia)
  authStore.user = {
    id: 'test-user',
    email: 'test@example.invalid',
    displayName: 'Test',
    isActive: true,
    isAdmin: false,
    emailVerified: true,
  }

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/me/reviews', name: 'my-reviews', component: MyReviewsView },
      { path: '/login', name: 'login', component: { template: '<div />' } },
    ],
  })
  await router.push('/me/reviews')
  await router.isReady()

  const wrapper = mount(MyReviewsView, { global: { plugins: [router, pinia] } })
  await flushPromises()
  return wrapper
}

describe('myReviewsView', () => {
  beforeEach(() => {
    localStorage.clear()
    getMyReviewsMock.mockReset()
    getMyReviewsMock.mockResolvedValue(myReviews.map(r => ({ ...r })))
  })

  it('lists every review newest first by default', async () => {
    const wrapper = await mountView()

    expect(wrapper.findAll('.rc')).toHaveLength(3)
    expect(wrapper.get('.my-reviews__count').text()).toBe('共 3 則評價')
    expect(wrapper.findAll('.rc__date').map(n => n.text()))
      .toEqual(['2026/03/01', '2026/02/01', '2026/01/01'])
  })

  it('offers each course and semester once, with its review count', async () => {
    const wrapper = await mountView()
    const [courseSelect, semesterSelect] = wrapper.findAll('.my-reviews__select')

    expect(courseSelect.findAll('option').map(o => o.text()))
      .toEqual(['全部課程', '資料結構（2）', '演算法（1）'])
    expect(semesterSelect.findAll('option').map(o => o.text()))
      .toEqual(['全部學期', '114-1（2）', '113-2（1）'])
  })

  it('narrows the list by course', async () => {
    const wrapper = await mountView()

    await wrapper.findAll('.my-reviews__select')[0].setValue('7')
    await flushPromises()

    expect(wrapper.findAll('.rc')).toHaveLength(2)
    expect(wrapper.get('.my-reviews__count').text()).toBe('共 2 則評價')
  })

  it('narrows the list by semester', async () => {
    const wrapper = await mountView()

    await wrapper.findAll('.my-reviews__select')[1].setValue('113-2')
    await flushPromises()

    expect(wrapper.findAll('.rc')).toHaveLength(1)
    expect(wrapper.get('.rc__date').text()).toBe('2026/03/01')
  })

  it('explains an empty result and clears the filters on request', async () => {
    const wrapper = await mountView()

    await wrapper.findAll('.my-reviews__select')[0].setValue('7')
    await wrapper.findAll('.my-reviews__select')[1].setValue('none')
    await flushPromises()
    expect(wrapper.get('.my-reviews__pending-text').text()).toBe('沒有符合篩選條件的評價。')

    await wrapper.get('.my-reviews__clear').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('.rc')).toHaveLength(3)
  })

  it('reorders by the selected sort', async () => {
    const wrapper = await mountView()

    await wrapper.findAll('.my-reviews__select')[2].setValue('likes-desc')
    await flushPromises()

    expect(wrapper.findAll('.rc__date').map(n => n.text()))
      .toEqual(['2026/02/01', '2026/01/01', '2026/03/01'])
  })

  it('switches the layout and renders compact rows without body text', async () => {
    const wrapper = await mountView()

    const compactButton = wrapper.findAll('.my-reviews__segment')[1]
    await compactButton.trigger('click')

    expect(wrapper.get('.my-reviews__list').classes()).toContain('my-reviews__list--compact')
    expect(wrapper.findAll('.rc--compact')).toHaveLength(3)
    expect(wrapper.find('.rc__content').exists()).toBe(false)

    await wrapper.findAll('.my-reviews__segment')[2].trigger('click')
    expect(wrapper.get('.my-reviews__list').classes()).toContain('my-reviews__list--grid')
    expect(wrapper.find('.rc__content').exists()).toBe(true)
  })

  it('restores the stored preference on the next visit', async () => {
    const first = await mountView()
    await first.findAll('.my-reviews__select')[0].setValue('9')
    await first.findAll('.my-reviews__segment')[1].trigger('click')
    await flushPromises()

    const second = await mountView()
    expect(second.findAll('.rc')).toHaveLength(1)
    expect(second.get('.my-reviews__list').classes()).toContain('my-reviews__list--compact')
  })

  it('drops a stored course filter that no longer matches any review', async () => {
    localStorage.setItem(
      'ncu-tldr:my-reviews-view',
      JSON.stringify({ courseId: 404, semester: 'all', sort: 'date-desc', layout: 'card' }),
    )

    const wrapper = await mountView()

    expect(wrapper.findAll('.rc')).toHaveLength(3)
    expect((wrapper.findAll('.my-reviews__select')[0].element as HTMLSelectElement).value)
      .toBe('all')
  })
})
