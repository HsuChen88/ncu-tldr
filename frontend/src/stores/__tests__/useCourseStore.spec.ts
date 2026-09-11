import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useCourseStore } from '../useCourseStore'

vi.mock('@/api/courses', () => ({
  getCourses: vi.fn(),
  getCourseById: vi.fn(),
}))

describe('useCourseStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('fetches course list', async () => {
    const { getCourses } = await import('@/api/courses')
    vi.mocked(getCourses).mockResolvedValueOnce([
      {
        id: 1,
        name: '演算法',
        teacher: '王大明',
        tags: ['實用'],
        ratings: { gain: 4.5, highScore: 4, easiness: 3, teacherStyle: 4.5 },
      },
    ])

    const store = useCourseStore()
    await store.fetchCourses()
    expect(store.courses).toHaveLength(1)
    expect(store.courses[0]?.name).toBe('演算法')
  })

  it('setSearchQuery updates searchQuery state and filteredCourses returns all courses', () => {
    const store = useCourseStore()
    store.courses = [
      {
        id: 2,
        name: '線性代數',
        teacher: '林博士',
        tags: ['理論'],
        ratings: { gain: 4, highScore: 3.5, easiness: 2.5, teacherStyle: 3.5 },
      },
      {
        id: 1,
        name: '演算法',
        teacher: '王大明',
        tags: ['實用'],
        ratings: { gain: 4.5, highScore: 4, easiness: 3, teacherStyle: 4.5 },
      },
    ]
    store.setSearchQuery('演算法')
    expect(store.searchQuery).toBe('演算法')
    // filteredCourses performs client-side sorting by id (no active sort criteria)
    expect(store.filteredCourses).toHaveLength(2)
    expect(store.filteredCourses[0]?.id).toBe(1)
    expect(store.filteredCourses[1]?.id).toBe(2)
  })
})
