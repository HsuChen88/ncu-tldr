import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useCoursePairsStore } from '../useCoursePairsStore'

vi.mock('@/api/client', () => ({
  request: vi.fn(),
}))

const mockPairs = [
  { courseId: 1, courseName: '演算法', teacher: '王老師' },
  { courseId: 2, courseName: '演算法', teacher: '李老師' },
  { courseId: 3, courseName: '資料結構', teacher: '王老師' },
]

describe('useCoursePairsStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('fetches pairs and sets state', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValueOnce({ pairs: mockPairs })

    const store = useCoursePairsStore()
    await store.fetchPairs()

    expect(store.pairs).toHaveLength(3)
    expect(store.isLoading).toBe(false)
  })

  it('does not re-fetch if already fetched', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValue({ pairs: mockPairs })

    const store = useCoursePairsStore()
    await store.fetchPairs()
    await store.fetchPairs()

    expect(request).toHaveBeenCalledTimes(1)
  })

  it('sets isLoading true during fetch', async () => {
    const { request } = await import('@/api/client')
    let resolveRequest!: (v: unknown) => void
    vi.mocked(request).mockReturnValueOnce(
      new Promise((resolve) => { resolveRequest = resolve }),
    )

    const store = useCoursePairsStore()
    const fetchPromise = store.fetchPairs()
    expect(store.isLoading).toBe(true)
    resolveRequest({ pairs: [] })
    await fetchPromise
    expect(store.isLoading).toBe(false)
  })

  it('getTeachersByCourseName returns all teachers when keyword is empty', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValueOnce({ pairs: mockPairs })
    const store = useCoursePairsStore()
    await store.fetchPairs()

    const teachers = store.getTeachersByCourseName('')
    expect(teachers).toContain('王老師')
    expect(teachers).toContain('李老師')
  })

  it('getTeachersByCourseName filters by course name', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValueOnce({ pairs: mockPairs })
    const store = useCoursePairsStore()
    await store.fetchPairs()

    const teachers = store.getTeachersByCourseName('演算法')
    expect(teachers).toContain('王老師')
    expect(teachers).toContain('李老師')
    expect(teachers).toHaveLength(2)
  })

  it('getCourseNamesByTeacher returns all names when keyword is empty', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValueOnce({ pairs: mockPairs })
    const store = useCoursePairsStore()
    await store.fetchPairs()

    const names = store.getCourseNamesByTeacher('')
    expect(names).toContain('演算法')
    expect(names).toContain('資料結構')
  })

  it('getCourseNamesByTeacher filters by teacher', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValueOnce({ pairs: mockPairs })
    const store = useCoursePairsStore()
    await store.fetchPairs()

    const names = store.getCourseNamesByTeacher('王老師')
    expect(names).toContain('演算法')
    expect(names).toContain('資料結構')
    expect(names).toHaveLength(2)
  })

  it('isValidPair returns true for existing pair', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValueOnce({ pairs: mockPairs })
    const store = useCoursePairsStore()
    await store.fetchPairs()

    expect(store.isValidPair('演算法', '王老師')).toBe(true)
  })

  it('isValidPair returns false for non-existing pair', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValueOnce({ pairs: mockPairs })
    const store = useCoursePairsStore()
    await store.fetchPairs()

    expect(store.isValidPair('演算法', '陳老師')).toBe(false)
  })

  it('getCourseIdByPair returns courseId for matching pair', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValueOnce({ pairs: mockPairs })
    const store = useCoursePairsStore()
    await store.fetchPairs()

    expect(store.getCourseIdByPair('演算法', '王老師')).toBe(1)
  })

  it('getCourseIdByPair returns undefined for non-matching pair', async () => {
    const { request } = await import('@/api/client')
    vi.mocked(request).mockResolvedValueOnce({ pairs: mockPairs })
    const store = useCoursePairsStore()
    await store.fetchPairs()

    expect(store.getCourseIdByPair('演算法', '不存在老師')).toBeUndefined()
  })
})
