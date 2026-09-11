import type { AuthUser } from '@/api/auth'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import router from '../index'

vi.mock('@/api/auth', () => ({
  login: vi.fn(),
  register: vi.fn(),
  getMe: vi.fn(),
  logoutApi: vi.fn(),
}))

function user(overrides: Partial<AuthUser> = {}): AuthUser {
  return {
    id: '1',
    email: 'demo@cc.ncu.edu.tw',
    displayName: 'Demo',
    isActive: true,
    isAdmin: false,
    emailVerified: true,
    ...overrides,
  }
}

describe('/admin-console route guard', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    vi.resetModules()
  })

  it('sends a guest to the login page', async () => {
    const { getMe } = await import('@/api/auth')
    vi.mocked(getMe).mockRejectedValue(new Error('not logged in'))

    await router.push('/admin-console')
    await router.isReady()

    expect(router.currentRoute.value.name).toBe('login')
  })

  it('hides the console from a non-admin user', async () => {
    const { getMe } = await import('@/api/auth')
    vi.mocked(getMe).mockResolvedValue(user({ isAdmin: false }))

    await router.push('/admin-console')
    await router.isReady()

    expect(router.currentRoute.value.name).toBe('not-found')
  })

  it('lets an admin through', async () => {
    const { getMe } = await import('@/api/auth')
    vi.mocked(getMe).mockResolvedValue(user({ isAdmin: true }))

    await router.push('/admin-console')
    await router.isReady()

    expect(router.currentRoute.value.name).toBe('admin-console')
  })
})
