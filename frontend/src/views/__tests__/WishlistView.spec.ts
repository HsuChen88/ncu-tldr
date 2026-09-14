import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { mockWishList } from '@/mock/wishList'
import WishlistView from '../WishlistView.vue'

const { getWishlistMock } = vi.hoisted(() => ({
  getWishlistMock: vi.fn(),
}))

vi.mock('@/api/wishlist', () => ({
  getWishlist: getWishlistMock,
  voteForCourse: vi.fn().mockResolvedValue(undefined),
  unvoteForCourse: vi.fn().mockResolvedValue(undefined),
}))

describe('wishlistView', () => {
  beforeEach(() => {
    getWishlistMock.mockReset()
    getWishlistMock.mockResolvedValue(mockWishList)
  })

  async function mountView() {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/wishlist', name: 'wishlist', component: WishlistView },
        { path: '/course/:id', name: 'course-detail', component: { template: '<div />' } },
      ],
    })
    await router.push('/wishlist')
    await router.isReady()
    const wrapper = mount(WishlistView, {
      global: { plugins: [router, createPinia()] },
    })
    await flushPromises()
    return { router, wrapper }
  }

  it('renders the complete ranking with positions and vote counts', async () => {
    const { wrapper } = await mountView()
    const items = wrapper.findAll('.wish-ranking__item')

    expect(items).toHaveLength(mockWishList.length)
    expect(items[0].find('.wish-ranking__number').text()).toBe('1')
    expect(items[0].find('.wish-ranking__title').text()).toBe('演算法')
    expect(items[0].find('.wish-ranking__votes').text()).toBe('5')
  })

  it('navigates to course detail when a ranking item is selected', async () => {
    const { router, wrapper } = await mountView()
    await wrapper.get('.wish-ranking__course').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('course-detail')
    expect(router.currentRoute.value.params.id).toBe('1')
  })

  it('renders an empty state when there are no wishes', async () => {
    getWishlistMock.mockResolvedValue([])
    const { wrapper } = await mountView()

    expect(wrapper.text()).toContain('還沒有任何許願')
    expect(wrapper.find('.wish-ranking').exists()).toBe(false)
  })
})
