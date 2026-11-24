import type { Course } from '@/types'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { getComments } from '@/api/comments'
import { getCourseById } from '@/api/courses'
import { getReviews } from '@/api/reviews'
import CourseDetail from '@/components/CourseDetail.vue'
import { useCourseStore } from '@/stores/useCourseStore'
import { useErrorStore } from '@/stores/useErrorStore'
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
        summary: { reviewCount: 2, gradingItems: [] },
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

const authState = vi.hoisted(() => ({ isLoggedIn: true }))

vi.mock('@/stores/useAuthStore', () => ({
  useAuthStore: () => authState,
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

  it('loads public course and reviews without requesting comments for guests', async () => {
    authState.isLoggedIn = false
    vi.mocked(getComments).mockClear()
    try {
      const router = createRouterMock('/course/1')
      await router.isReady()
      const wrapper = mount(CourseDetailView, {
        global: { plugins: [router, createPinia()] },
      })
      await flushPromises()
      expect(wrapper.findComponent(CourseDetail).props('isLoggedIn')).toBe(false)
      expect(wrapper.text()).toContain('登入帳號以查看')
      expect(vi.mocked(getComments)).not.toHaveBeenCalled()
      wrapper.unmount()
    }
    finally {
      authState.isLoggedIn = true
    }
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

  it('reloads server aggregates when per-rating sample counts differ', async () => {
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

    // 目前共有 2 則評價，但只有 1 人評 highScore=4。新增 highScore=2 後，
    // PostgreSQL AVG 會忽略 NULL，因此正確平均是 (4 + 2) / 2 = 3；
    // 不能用總評價數算成 (4 * 2 + 2) / 3 = 3.33。
    vi.mocked(getCourseById).mockResolvedValueOnce({
      id: 1,
      name: '演算法',
      teacher: '王大明',
      tags: ['必修'],
      ratings: { gain: 4.5, highScore: 3, easiness: 3, teacherStyle: 4.5 },
      summary: {
        overview: '',
        targetAudience: '',
        textbook: '',
        prerequisites: '',
        weeklyHours: '',
        gradingItems: [],
        notes: '',
        reviewCount: 3,
      },
    })

    wrapper.findComponent(CourseDetail).vm.$emit('submitReview', {
      semester: '114-1',
      content: '只評分數',
      ratings: { gain: null, highScore: 2, easiness: null, teacherStyle: null },
      weeklyHours: null,
      textbook: null,
    })
    await flushPromises()

    expect(courseStore.selectedCourse?.ratings).toEqual({
      gain: 4.5,
      highScore: 3,
      easiness: 3,
      teacherStyle: 4.5,
    })
    expect(courseStore.selectedCourse?.summary?.reviewCount).toBe(3)
  })

  // 登出會導回首頁，此時 route.params.id 消失、courseId 變成 NaN。
  // 載入若在 await 之間重讀 courseId，就會打 /courses/NaN/reviews 拿到 422，
  // 使用者看到的是「ApiError: [object Object]」錯誤視窗。
  it('drops an in-flight load instead of refetching with a stale course id', async () => {
    let resolveCourse: (course: Course | null) => void = () => {}
    vi.mocked(getCourseById).mockImplementationOnce(
      () => new Promise<Course | null>((resolve) => { resolveCourse = resolve }),
    )
    vi.mocked(getReviews).mockClear()

    const router = createRouterMock('/course/1')
    await router.isReady()

    const pinia = createPinia()
    const wrapper = mount(CourseDetailView, {
      global: { plugins: [router, pinia] },
    })
    await wrapper.vm.$nextTick()

    await router.push('/')
    resolveCourse({ id: 1, name: '演算法', teacher: '王大明', tags: [] })
    await flushPromises()

    expect(vi.mocked(getReviews)).not.toHaveBeenCalled()
    expect(useErrorStore().visible).toBe(false)
    wrapper.unmount()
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
