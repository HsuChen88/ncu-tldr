import { afterEach, describe, expect, it, vi } from 'vitest'
import { request } from '@/api/client'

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
