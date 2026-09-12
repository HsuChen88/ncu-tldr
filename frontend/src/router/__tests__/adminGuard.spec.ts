import type { AuthUser } from '@/api/auth'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import router from '../index'

const { getMaintenanceStatusMock } = vi.hoisted(() => ({ getMaintenanceStatusMock: vi.fn() }))

vi.mock('@/api/admin', async importOriginal => ({
  ...await importOriginal<typeof import('@/api/admin')>(),
  getMaintenanceStatus: getMaintenanceStatusMock,
}))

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
    getMaintenanceStatusMock.mockResolvedValue({ mode: 'off', active: false, startsAt: null, endsAt: null })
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

  it('shows maintenance to a guest while the policy is active', async () => {
    const { getMe } = await import('@/api/auth')
    vi.mocked(getMe).mockRejectedValue(new Error('not logged in'))
    getMaintenanceStatusMock.mockResolvedValue({ mode: 'manual', active: true, startsAt: null, endsAt: null })

    await router.push('/')
    await router.isReady()

    expect(router.currentRoute.value.name).toBe('maintenance')
  })
})
