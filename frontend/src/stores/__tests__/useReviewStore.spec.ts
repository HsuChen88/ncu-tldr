import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useReviewStore } from '../useReviewStore'

vi.mock('@/api/reviews', () => ({
  getReviews: vi.fn(),
  createReview: vi.fn(),
  deleteReview: vi.fn(),
  getMyReviews: vi.fn(),
}))

vi.mock('@/api/likes', () => ({
  reactToReview: vi.fn().mockResolvedValue({ likes: 1, dislikes: 0, userReaction: 'like' }),
}))

vi.mock('@/stores/useAuthStore', () => ({
  useAuthStore: vi.fn(() => ({ isLoggedIn: true })),
}))

const mockReview = {
  id: 1,
  user: 'User',
  title: '心得',
  content: '內容',
  date: '2026-02-27',
  likes: 0,
  dislikes: 0,
}

describe('useReviewStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('fetches reviews by course', async () => {
    const { getReviews } = await import('@/api/reviews')
    vi.mocked(getReviews).mockResolvedValueOnce([mockReview])

    const store = useReviewStore()
    await store.fetchReviews(1)
    expect(store.getCourseReviews(1)).toHaveLength(1)
    expect(store.totalReviewCount).toBe(1)
  })

  it('getCourseReviews returns empty array for unloaded course', () => {
    const store = useReviewStore()
    expect(store.getCourseReviews(999)).toEqual([])
  })

  it('submits review and prepends to list', async () => {
    const { createReview } = await import('@/api/reviews')
    vi.mocked(createReview).mockResolvedValueOnce({
      id: 2,
      user: 'User',
      title: '心得',
      content: '內容',
      date: '2026-02-27',
      likes: 0,
      dislikes: 0,
    })

    const store = useReviewStore()
    const saved = await store.submitReview(1, {
      semester: '114-1',
      title: '心得',
      content: '內容',
      ratings: { gain: 5, highScore: 4, easiness: 3, teacherStyle: 4 },
      weeklyHours: null,
      textbook: null,
    })
    expect(saved.id).toBe(2)
    expect(store.getCourseReviews(1)).toHaveLength(1)
  })

  it('submitReview throws when not logged in', async () => {
    const { useAuthStore } = await import('@/stores/useAuthStore')
    vi.mocked(useAuthStore).mockReturnValueOnce({ isLoggedIn: false } as ReturnType<typeof useAuthStore>)

    const store = useReviewStore()
    await expect(
      store.submitReview(1, {
        semester: '114-1',
        title: 'T',
        content: 'C',
        ratings: { gain: 0, highScore: 0, easiness: 0, teacherStyle: 0 },
        weeklyHours: null,
        textbook: null,
      }),
    ).rejects.toThrow('登入後才能提交評價')
  })

  it('reactToItem optimistically updates likes', async () => {
    const { getReviews } = await import('@/api/reviews')
    vi.mocked(getReviews).mockResolvedValueOnce([{ ...mockReview, likes: 0 }])

    const store = useReviewStore()
    await store.fetchReviews(1)
    await store.reactToItem(1, 1, 'like')

    expect(store.getCourseReviews(1)[0]?.likes).toBe(1)
  })

  it('reactToItem optimistically updates dislikes', async () => {
    const { getReviews } = await import('@/api/reviews')
    vi.mocked(getReviews).mockResolvedValueOnce([{ ...mockReview, dislikes: 0 }])

    const store = useReviewStore()
    await store.fetchReviews(1)
    await store.reactToItem(1, 1, 'dislike')

    expect(store.getCourseReviews(1)[0]?.dislikes).toBe(1)
  })

  it('fetchMyReviews loads my reviews', async () => {
    const { getMyReviews } = await import('@/api/reviews')
    vi.mocked(getMyReviews).mockResolvedValueOnce([mockReview])

    const store = useReviewStore()
    await store.fetchMyReviews()

    expect(store.myReviews).toHaveLength(1)
    expect(store.isLoading).toBe(false)
  })

  it('fetchMyReviews throws when not logged in', async () => {
    const { useAuthStore } = await import('@/stores/useAuthStore')
    vi.mocked(useAuthStore).mockReturnValueOnce({ isLoggedIn: false } as ReturnType<typeof useAuthStore>)

    const store = useReviewStore()
    await expect(store.fetchMyReviews()).rejects.toThrow('請先登入')
  })

  it('removeReview deletes from course list and myReviews', async () => {
    const { getReviews, deleteReview, getMyReviews } = await import('@/api/reviews')
    vi.mocked(getReviews).mockResolvedValueOnce([mockReview])
    vi.mocked(getMyReviews).mockResolvedValueOnce([mockReview])
    vi.mocked(deleteReview).mockResolvedValueOnce(undefined)

    const store = useReviewStore()
    await store.fetchReviews(1)
    await store.fetchMyReviews()
    await store.removeReview(1, 1)

    expect(store.getCourseReviews(1)).toHaveLength(0)
    expect(store.myReviews).toHaveLength(0)
  })

  it('removeReview throws when not logged in', async () => {
    const { useAuthStore } = await import('@/stores/useAuthStore')
    vi.mocked(useAuthStore).mockReturnValueOnce({ isLoggedIn: false } as ReturnType<typeof useAuthStore>)

    const store = useReviewStore()
    await expect(store.removeReview(1, 1)).rejects.toThrow('登入後才能刪除評價')
  })
})
