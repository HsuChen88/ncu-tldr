import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import { mockWishList } from '@/mock/wishList'
import { useAuthStore } from '@/stores/useAuthStore'
import { useLoginPromptStore } from '@/stores/useLoginPromptStore'
import { useWishStore } from '@/stores/useWishStore'
import WishingWell from '../WishingWell.vue'
import WishingWellFormToast from '../WishingWellFormToast.vue'

vi.mock('@/api/wishlist', async (importOriginal) => {
  const mod = await importOriginal() as typeof import('@/api/wishlist')
  return {
    ...mod,
    getWishlist: vi.fn().mockResolvedValue(mockWishList),
    voteForCourse: vi.fn().mockResolvedValue(undefined),
    unvoteForCourse: vi.fn().mockResolvedValue(undefined),
  }
})

vi.mock('@/stores/useCoursePairsStore', () => ({
  useCoursePairsStore: () => ({
    fetchPairs: vi.fn().mockResolvedValue(undefined),
    pairs: [],
    isLoading: false,
    getTeachersByCourseName: vi.fn().mockReturnValue([]),
    getCourseNamesByTeacher: vi.fn().mockReturnValue([]),
    isValidPair: vi.fn().mockReturnValue(false),
    getCourseIdByPair: vi.fn().mockReturnValue(undefined),
  }),
}))

describe('wishingWell', () => {
  async function mountWishingWell() {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', component: { template: '<div />' } },
        { path: '/wishlist', name: 'wishlist', component: { template: '<div />' } },
      ],
    })
    const pinia = createPinia()
    setActivePinia(pinia)
    useAuthStore().user = {
      id: 'test-user',
      email: 'test@example.invalid',
      displayName: 'Test',
      isActive: true,
      isAdmin: false,
      emailVerified: true,
    }
    const wrapper = mount(WishingWell, {
      global: {
        plugins: [pinia, router],
      },
    })
    await nextTick()
    return wrapper
  }

  it('renders title', async () => {
    const wrapper = await mountWishingWell()
    expect(wrapper.text()).toContain('許願池')
  })

  it('renders wish list items', async () => {
    const wrapper = await mountWishingWell()
    const items = wrapper.findAll('.wish-ranking__item')
    expect(items.length).toBeGreaterThan(0)
  })

  it('renders course titles and vote counts', async () => {
    const wrapper = await mountWishingWell()
    const items = wrapper.findAll('.wish-ranking__item')
    items.forEach((item) => {
      expect(item.find('.wish-ranking__title').exists()).toBe(true)
      expect(item.find('.wish-ranking__votes').exists()).toBe(true)
    })
  })

  it('renders item numbers', async () => {
    const wrapper = await mountWishingWell()
    const numbers = wrapper.findAll('.wish-ranking__number')
    numbers.forEach((num, idx) => {
      expect(num.text()).toBe(`${idx + 1}`)
    })
  })

  it('limits the home preview to five wishes', async () => {
    const wrapper = await mountWishingWell()
    expect(wrapper.findAll('.wish-ranking__item')).toHaveLength(5)
  })

  it('links to the complete ranking page', async () => {
    const wrapper = await mountWishingWell()
    const link = wrapper.get('.wishing-well__ranking-link')
    expect(link.text()).toBe('查看完整排行')
    expect(link.attributes('href')).toBe('/wishlist')
  })

  it('emits select-course event when item is clicked', async () => {
    const wrapper = await mountWishingWell()
    const firstItem = wrapper.find('.wish-ranking__course')
    await firstItem.trigger('click')
    expect(wrapper.emitted('selectCourse')).toBeTruthy()
  })

  it('renders add button with image', async () => {
    const wrapper = await mountWishingWell()
    const addBtn = wrapper.find('.wishing-well__add-btn')
    expect(addBtn.exists()).toBe(true)
    expect(addBtn.find('img').exists()).toBe(true)
  })

  it('opens wishing well form toast when add button is clicked', async () => {
    const wrapper = await mountWishingWell()
    await wrapper.get('.wishing-well__add-btn').trigger('click')
    expect(wrapper.findComponent(WishingWellFormToast).exists()).toBe(true)
  })

  it('prompts guests instead of opening the wish form', async () => {
    const wrapper = await mountWishingWell()
    useAuthStore().user = null
    await wrapper.get('.wishing-well__add-btn').trigger('click')
    expect(useLoginPromptStore().visible).toBe(true)
    expect(wrapper.findComponent(WishingWellFormToast).exists()).toBe(false)
  })

  it('adds a new wish item after voting', async () => {
    const pinia = createPinia()
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', component: { template: '<div />' } },
        { path: '/wishlist', name: 'wishlist', component: { template: '<div />' } },
      ],
    })
    const wrapper = mount(WishingWell, {
      global: {
        plugins: [pinia, router],
      },
    })
    await nextTick()
    await vi.waitFor(() => {
      expect(wrapper.findAll('.wish-ranking__item').length).toBe(mockWishList.length)
    }, { timeout: 2000 })

    setActivePinia(pinia)
    const wishStore = useWishStore()
    wishStore.wishes = [
      ...wishStore.wishes,
      { courseId: 999, title: '雲端原生應用', voteCount: 1, hasVoted: true },
    ]
    await nextTick()

    const items = wrapper.findAll('.wish-ranking__item')
    expect(items).toHaveLength(5)
    expect(wrapper.text()).not.toContain('雲端原生應用')
  })

  it('renders background cards for stacking effect', async () => {
    const wrapper = await mountWishingWell()
    expect(wrapper.find('.wishing-well__bg-card--1').exists()).toBe(true)
    expect(wrapper.find('.wishing-well__bg-card--2').exists()).toBe(true)
  })
})
