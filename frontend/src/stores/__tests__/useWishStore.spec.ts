import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useWishStore } from '../useWishStore'

vi.mock('@/api/wishlist', () => ({
  getWishlist: vi.fn(),
  voteForCourse: vi.fn(),
  unvoteForCourse: vi.fn(),
}))

describe('useWishStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('fetches and sorts wishes by vote count', async () => {
    const { getWishlist } = await import('@/api/wishlist')
    vi.mocked(getWishlist).mockResolvedValueOnce([
      { courseId: 1, title: 'A', voteCount: 1, hasVoted: false },
      { courseId: 2, title: 'B', voteCount: 4, hasVoted: false },
    ])

    const store = useWishStore()
    await store.fetchWishlist()
    expect(store.sortedWishes[0]?.courseId).toBe(2)
  })

  it('votes for a course and refreshes wishlist', async () => {
    const { getWishlist, voteForCourse } = await import('@/api/wishlist')
    vi.mocked(voteForCourse).mockResolvedValueOnce(undefined)
    vi.mocked(getWishlist).mockResolvedValueOnce([
      { courseId: 3, title: '新課程', voteCount: 1, hasVoted: true },
    ])

    const store = useWishStore()
    await store.voteForCourseById(3)
    expect(store.wishes).toHaveLength(1)
    expect(store.wishes[0]?.voteCount).toBe(1)
    expect(store.wishes[0]?.hasVoted).toBe(true)
  })
})
