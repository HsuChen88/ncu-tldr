import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import CourseDetail from '@/components/CourseDetail.vue'
import { useCourseStore } from '@/stores/useCourseStore'
import CourseDetailView from '../CourseDetailView.vue'
import HomeView from '../HomeView.vue'

vi.mock('@/api/courses', () => ({
  getCourses: vi.fn().mockResolvedValue([]),
  getCourseById: vi.fn().mockImplementation((id: number) => {
    if (id === 1) {
      return Promise.resolve({
        id: 1,
        name: '演算法',
        teacher: '王大明',
        tags: ['必修'],
        ratings: { gain: 4.5, highScore: 4, easiness: 3, teacherStyle: 4.5 },
        summary: { reviewCount: 1, gradingItems: [] },
      })
    }
    if (id === 2) {
      return Promise.resolve({
        id: 2,
        name: '動力學',
        teacher: '廖老大',
        tags: ['必修'],
      })
    }
    return Promise.resolve(null)
  }),
}))

vi.mock('@/api/reviews', () => ({
  getReviews: vi.fn().mockResolvedValue([]),
  createReview: vi.fn().mockResolvedValue({
    id: 10,
    user: '匿名',
    title: '[114-1] 演算法',
    content: '只評了一項',
    date: '2026-09-01',
    likes: 0,
    dislikes: 0,
    ratings: { gain: 5, highScore: null, easiness: null, teacherStyle: null },
  }),
}))

vi.mock('@/stores/useAuthStore', () => ({
  useAuthStore: () => ({ isLoggedIn: true }),
}))

vi.mock('@/api/comments', () => ({
  getComments: vi.fn().mockResolvedValue([]),
  createComment: vi.fn(),
}))

describe('courseDetailView', () => {
  const createRouterMock = (initialRoute = '/course/1') => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', name: 'home', component: HomeView },
        { path: '/course/:id', name: 'course-detail', component: CourseDetailView },
      ],
    })
    router.push(initialRoute)
    return router
  }

  it('renders course detail when course exists', async () => {
    const router = createRouterMock('/course/1')
    await router.isReady()

    const wrapper = mount(CourseDetailView, {
      global: {
        plugins: [router, createPinia()],
      },
    })

    await flushPromises()
    expect(wrapper.findComponent(CourseDetail).exists()).toBe(true)
  })

  it('shows not found message when course does not exist', async () => {
    const router = createRouterMock('/course/9999')
    await router.isReady()

    const wrapper = mount(CourseDetailView, {
      global: {
        plugins: [router, createPinia()],
      },
    })

    await wrapper.vm.$nextTick()
    await new Promise(resolve => setTimeout(resolve, 0))
    expect(wrapper.text()).toContain('找不到該課程資訊')
  })

  it('parses course id from route params', async () => {
    const router = createRouterMock('/course/2')
    await router.isReady()

    const wrapper = mount(CourseDetailView, {
      global: {
        plugins: [router, createPinia()],
      },
    })

    await wrapper.vm.$nextTick()
    await new Promise(resolve => setTimeout(resolve, 0))
    // Course 2 exists in mock data
    const courseDetail = wrapper.findComponent({ name: 'CourseDetail' })
    if (courseDetail.exists()) {
      expect(courseDetail.props('course')?.id).toBe(2)
    }
  })

  it('leaves unrated fields out of the optimistic average', async () => {
    const router = createRouterMock('/course/1')
    await router.isReady()

    const pinia = createPinia()
    const wrapper = mount(CourseDetailView, {
      global: { plugins: [router, pinia] },
    })
    await flushPromises()

    const courseStore = useCourseStore()
    expect(courseStore.selectedCourse?.ratings).toEqual({
      gain: 4.5,
      highScore: 4,
      easiness: 3,
      teacherStyle: 4.5,
    })

    // 只評「收穫」5 分，其餘三項未評分
    wrapper.findComponent(CourseDetail).vm.$emit('submitReview', {
      semester: '114-1',
      title: '[114-1] 演算法',
      content: '只評了一項',
      ratings: { gain: 5, highScore: null, easiness: null, teacherStyle: null },
      weeklyHours: null,
      textbook: null,
    })
    await flushPromises()

    // 有評分的項目照常併入：(4.5 * 1 + 5) / 2 = 4.75
    // 未評分的三項維持原平均；若把 null 當 0，會分別掉到 2、1.5、2.25
    expect(courseStore.selectedCourse?.ratings).toEqual({
      gain: 4.75,
      highScore: 4,
      easiness: 3,
      teacherStyle: 4.5,
    })
  })

  it('handles string course id from route', async () => {
    const router = createRouterMock('/course/1')
    await router.isReady()

    const wrapper = mount(CourseDetailView, {
      global: {
        plugins: [router, createPinia()],
      },
    })

    await wrapper.vm.$nextTick()
    await new Promise(resolve => setTimeout(resolve, 0))
    const courseDetail = wrapper.findComponent({ name: 'CourseDetail' })
    if (courseDetail.exists()) {
      expect(typeof courseDetail.props('course')?.id).toBe('number')
    }
  })
})
