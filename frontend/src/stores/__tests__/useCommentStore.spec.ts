import type { CourseComment } from '@/types'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useCommentStore } from '../useCommentStore'

vi.mock('@/api/comments', () => ({
  getComments: vi.fn(),
  createComment: vi.fn(),
  deleteComment: vi.fn(),
}))

vi.mock('@/api/likes', () => ({
  reactToComment: vi.fn().mockResolvedValue({ likes: 1, dislikes: 0, userReaction: 'like' }),
}))

vi.mock('@/stores/useAuthStore', () => ({
  useAuthStore: vi.fn(() => ({ isLoggedIn: true })),
}))

const mockComment: CourseComment = {
  id: 1,
  user: '匿名',
  title: '留言標題',
  content: '留言內容',
  date: '2024-01-01',
  likes: 0,
  dislikes: 0,
}

describe('useCommentStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('fetchComments loads comments for course', async () => {
    const { getComments } = await import('@/api/comments')
    vi.mocked(getComments).mockResolvedValueOnce([mockComment])

    const store = useCommentStore()
    await store.fetchComments(1)

    expect(store.getCourseComments(1)).toHaveLength(1)
    expect(store.isLoading).toBe(false)
  })

  it('getCourseComments returns empty array for unloaded course', () => {
    const store = useCommentStore()
    expect(store.getCourseComments(999)).toEqual([])
  })

  it('addReply creates comment and appends to list', async () => {
    const { getComments, createComment } = await import('@/api/comments')
    vi.mocked(getComments).mockResolvedValueOnce([mockComment])
    vi.mocked(createComment).mockResolvedValueOnce({
      id: 2,
      user: 'B',
      title: '回覆',
      content: '回覆內容',
      date: '2024-01-02',
      likes: 0,
      dislikes: 0,
    })

    const store = useCommentStore()
    await store.fetchComments(1)
    const reply = await store.addReply(1, { content: '回覆內容' })

    expect(reply.id).toBe(2)
    expect(store.getCourseComments(1)).toHaveLength(2)
  })

  it('addReply throws if not logged in', async () => {
    const { useAuthStore } = await import('@/stores/useAuthStore')
    vi.mocked(useAuthStore).mockReturnValueOnce({ isLoggedIn: false } as ReturnType<typeof useAuthStore>)

    const store = useCommentStore()
    await expect(store.addReply(1, { content: '測試' })).rejects.toThrow('登入後才能留言')
  })

  it('reactToItem optimistically updates likes', async () => {
    const { getComments } = await import('@/api/comments')
    vi.mocked(getComments).mockResolvedValueOnce([{ ...mockComment, likes: 0 }])

    const store = useCommentStore()
    await store.fetchComments(1)
    await store.reactToItem(1, 1, 'like')

    expect(store.getCourseComments(1)[0]?.likes).toBe(1)
  })

  it('reactToItem optimistically updates dislikes', async () => {
    const { getComments } = await import('@/api/comments')
    vi.mocked(getComments).mockResolvedValueOnce([{ ...mockComment, dislikes: 0 }])

    const store = useCommentStore()
    await store.fetchComments(1)
    await store.reactToItem(1, 1, 'dislike')

    expect(store.getCourseComments(1)[0]?.dislikes).toBe(1)
  })

  it('removeComment soft-deletes comment', async () => {
    const { getComments, deleteComment } = await import('@/api/comments')
    vi.mocked(getComments).mockResolvedValueOnce([mockComment])
    vi.mocked(deleteComment).mockResolvedValueOnce(undefined)

    const store = useCommentStore()
    await store.fetchComments(1)
    await store.removeComment(1, 1)

    const comments = store.getCourseComments(1)
    expect(comments[0]?.isDeleted).toBe(true)
    expect(comments[0]?.content).toBe('此留言已刪除')
  })

  it('removeComment throws if not logged in', async () => {
    const { useAuthStore } = await import('@/stores/useAuthStore')
    vi.mocked(useAuthStore).mockReturnValueOnce({ isLoggedIn: false } as ReturnType<typeof useAuthStore>)

    const store = useCommentStore()
    await expect(store.removeComment(1, 1)).rejects.toThrow('登入後才能刪除留言')
  })
})
