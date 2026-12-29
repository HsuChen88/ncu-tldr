import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import router from '../index'

const auth = vi.hoisted(() => ({ isLoggedIn: true }))

vi.mock('@/stores/useAuthStore', () => ({
  useAuthStore: () => ({
    hydrateFromStorage: vi.fn().mockResolvedValue(undefined),
    get isLoggedIn() { return auth.isLoggedIn },
  }),
}))

describe('router', () => {
  it('has home route', () => {
    const homeRoute = router.getRoutes().find(r => r.name === 'home')
    expect(homeRoute).toBeDefined()
    expect(homeRoute?.path).toBe('/')
  })

  it('has course detail route', () => {
    const detailRoute = router.getRoutes().find(r => r.name === 'course-detail')
    expect(detailRoute).toBeDefined()
    expect(detailRoute?.path).toBe('/course/:id')
  })

  it('keeps the full wishlist ranking public', () => {
    const wishlistRoute = router.getRoutes().find(r => r.name === 'wishlist')
    expect(wishlistRoute).toBeDefined()
    expect(wishlistRoute?.path).toBe('/wishlist')
    expect(wishlistRoute?.meta.requiresAuth).toBeUndefined()
  })

  it('keeps home and course detail public while disabling the forum', () => {
    expect(router.getRoutes().find(r => r.name === 'home')?.meta.requiresAuth).toBeUndefined()
    expect(router.getRoutes().find(r => r.name === 'course-detail')?.meta.requiresAuth).toBeUndefined()
    expect(router.getRoutes().find(r => r.name === 'posts')?.redirect).toEqual({ name: 'home' })
    expect(router.getRoutes().find(r => r.name === 'post-detail')?.redirect).toEqual({ name: 'home' })
  })

  it('allows a guest to navigate between home and course detail', async () => {
    auth.isLoggedIn = false
    try {
      await router.push('/')
      expect(router.currentRoute.value.name).toBe('home')
      await router.push('/course/1')
      expect(router.currentRoute.value.name).toBe('course-detail')
      await router.push('/posts')
      expect(router.currentRoute.value.name).toBe('home')
      await router.push('/posts/new')
      expect(router.currentRoute.value.name).toBe('home')
      await router.push('/posts/1')
      expect(router.currentRoute.value.name).toBe('home')
    }
    finally {
      auth.isLoggedIn = true
    }
  })

  it('course detail route accepts id param', () => {
    const detailRoute = router.getRoutes().find(r => r.name === 'course-detail')
    expect(detailRoute?.path).toContain(':id')
  })

  it('course detail route has props enabled', () => {
    const detailRoute = router.getRoutes().find(r => r.name === 'course-detail')
    expect(detailRoute?.props).toBeTruthy()
  })

  it('navigates to home route', async () => {
    await router.push('/')
    expect(router.currentRoute.value.name).toBe('home')
  })

  it('navigates to course detail route', async () => {
    await router.push('/course/1')
    expect(router.currentRoute.value.name).toBe('course-detail')
    expect(router.currentRoute.value.params.id).toBe('1')
  })

  it('scrolls to top on navigation', async () => {
    const testRouter = createRouter({
      history: createMemoryHistory(),
      routes: router.getRoutes(),
      scrollBehavior: router.options.scrollBehavior,
    })

    const scrollBehavior = testRouter.options.scrollBehavior
    if (scrollBehavior) {
      const result = scrollBehavior(
        { path: '/course/1' } as any,
        { path: '/' } as any,
        null,
      )
      expect(result).toEqual({ top: 0 })
    }
  })

  it('restores saved position when available', async () => {
    const testRouter = createRouter({
      history: createMemoryHistory(),
      routes: router.getRoutes(),
      scrollBehavior: router.options.scrollBehavior,
    })

    const scrollBehavior = testRouter.options.scrollBehavior
    if (scrollBehavior) {
      const savedPosition = { top: 100, left: 0 }
      const result = scrollBehavior(
        { path: '/course/1' } as any,
        { path: '/' } as any,
        savedPosition,
      )
      expect(result).toEqual(savedPosition)
    }
  })
})
