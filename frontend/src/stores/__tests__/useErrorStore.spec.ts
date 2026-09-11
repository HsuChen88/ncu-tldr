import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import { ApiError } from '@/api/client'
import { useErrorStore } from '../useErrorStore'

describe('useErrorStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('starts hidden', () => {
    const store = useErrorStore()
    expect(store.visible).toBe(false)
    expect(store.context).toBeNull()
  })

  it('captures an Error with its message and stack', () => {
    const store = useErrorStore()
    const error = new TypeError('boom')
    store.captureException(error)

    expect(store.visible).toBe(true)
    expect(store.context?.message).toBe('TypeError: boom')
    expect(store.context?.stack).toBe(error.stack)
  })

  it('keeps the errorId of an ApiError so the report can be correlated', () => {
    const store = useErrorStore()
    store.captureException(new ApiError('server exploded', 500, 'err-123'))

    expect(store.context?.errorId).toBe('err-123')
  })

  it('captures non-Error values', () => {
    const store = useErrorStore()
    store.captureException('plain string failure')
    expect(store.context?.message).toBe('plain string failure')
  })

  it('merges extra context from the caller', () => {
    const store = useErrorStore()
    store.captureException(new Error('nope'), {
      apiPath: 'GET /api/v1/courses',
      httpStatus: 503,
    })

    expect(store.context?.apiPath).toBe('GET /api/v1/courses')
    expect(store.context?.httpStatus).toBe(503)
  })

  it('ignores a repeat of the same error while the dialog is open', () => {
    const store = useErrorStore()
    store.captureException(new Error('same'), { httpStatus: 500 })
    store.captureException(new Error('same'), { httpStatus: 502 })

    expect(store.context?.httpStatus).toBe(500)
  })

  it('lets a caller show specific copy and still carry report context', () => {
    const store = useErrorStore()
    store.show({
      title: '已經註冊過了',
      message: '直接去登入吧',
      context: { message: 'register conflict', httpStatus: 409 },
    })

    expect(store.visible).toBe(true)
    expect(store.title).toBe('已經註冊過了')
    expect(store.context?.message).toBe('register conflict')
    expect(store.context?.httpStatus).toBe(409)
  })

  it('clears the visible flag on close', () => {
    const store = useErrorStore()
    store.captureException(new Error('boom'))
    store.close()
    expect(store.visible).toBe(false)
  })
})
