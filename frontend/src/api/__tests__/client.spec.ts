import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useErrorStore } from '@/stores/useErrorStore'
import { ApiError, NETWORK_ERROR_STATUS, request } from '../client'

const { routerPushMock } = vi.hoisted(() => ({ routerPushMock: vi.fn() }))

vi.mock('@/router', () => ({
  default: { currentRoute: { value: { name: 'home' } }, push: routerPushMock },
}))

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('calls the versioned API path on the current origin', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: 'ok' }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(request<{ status: string }>('/api/v1/health')).resolves.toEqual({ status: 'ok' })
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/health', expect.objectContaining({
      credentials: 'include',
    }))
  })
})

describe('api client error routing', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('opens the global error dialog for a 5xx and keeps the correlation id', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse(500, { detail: '伺服器錯誤', errorId: 'err-9' })),
    )

    await expect(request('/api/v1/courses')).rejects.toMatchObject({
      status: 500,
      errorId: 'err-9',
    })

    const store = useErrorStore()
    expect(store.visible).toBe(true)
    expect(store.context?.errorId).toBe('err-9')
    expect(store.context?.apiPath).toBe('GET /api/v1/courses')
    expect(store.context?.httpStatus).toBe(500)
  })

  it('opens the maintenance page without reporting an expected maintenance response', async () => {
    routerPushMock.mockReset()
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(503, {
      detail: '系統維護中，請稍後再試。',
      code: 'SYSTEM_MAINTENANCE',
    })))

    await expect(request('/api/v1/courses')).rejects.toMatchObject({ status: 503 })
    expect(routerPushMock).toHaveBeenCalledWith({ name: 'maintenance' })
    expect(useErrorStore().visible).toBe(false)
  })

  it('leaves 4xx handling to the caller', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(409, { detail: '已存在' })))

    await expect(request('/api/v1/wishlist/1', { method: 'POST' })).rejects.toBeInstanceOf(ApiError)
    expect(useErrorStore().visible).toBe(false)
  })

  it('renders a FastAPI validation detail as text instead of [object Object]', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(422, {
      detail: [{
        type: 'int_parsing',
        loc: ['path', 'course_id'],
        msg: 'Input should be a valid integer, unable to parse string as an integer',
        input: 'NaN',
      }],
    })))

    await expect(request('/api/v1/courses/NaN/reviews')).rejects.toMatchObject({
      status: 422,
      message: 'path.course_id: Input should be a valid integer, unable to parse string as an integer',
    })
  })

  it('reports a network failure as a status-0 ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    await expect(request('/api/v1/courses')).rejects.toMatchObject({
      status: NETWORK_ERROR_STATUS,
    })
    expect(useErrorStore().visible).toBe(true)
  })

  it('does not open the dialog when the caller opts out', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(500, { detail: '壞掉了' })))

    await expect(
      request('/api/v1/error-reports', { method: 'POST', skipGlobalErrorToast: true }),
    ).rejects.toBeInstanceOf(ApiError)
    expect(useErrorStore().visible).toBe(false)
  })

  it('does not redirect a guest when the initial auth probe has no session', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse(401, { detail: 'Not authenticated' }))
      .mockResolvedValueOnce(jsonResponse(401, { detail: 'No refresh session' }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(request('/api/v1/auth/me')).rejects.toMatchObject({ status: 401 })
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(useErrorStore().visible).toBe(false)
  })
})
