import type { Course } from '@/types'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { SAVED_COURSES_STORAGE_KEY } from '../useSavedCourses'

const { storeCourses } = vi.hoisted(() => ({
  storeCourses: { value: [] as Course[] },
}))

vi.mock('@/stores/useCourseStore', () => ({
  useCourseStore: vi.fn(() => ({
    get courses() { return storeCourses.value },
  })),
}))

const allCourses: Course[] = [
  { id: 1, name: '演算法', teacher: '王老師', tags: [], time: '一3 / 一4' },
  { id: 2, name: '資料結構', teacher: '李老師', tags: [] },
  { id: 3, name: '作業系統', teacher: '張老師', tags: [] },
]
const course = (id: number) => allCourses.find(c => c.id === id)!

describe('useSavedCourses', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    storeCourses.value = allCourses
    vi.resetModules()
  })

  afterEach(() => {
    vi.resetModules()
  })

  async function getComposable() {
    const { useSavedCourses } = await import('../useSavedCourses')
    return useSavedCourses()
  }

  it('isSaved returns false when course not saved', async () => {
    const { isSaved } = await getComposable()
    expect(isSaved(1)).toBe(false)
  })

  it('toggleSave saves a course', async () => {
    const { toggleSave, isSaved } = await getComposable()
    toggleSave(course(1))
    expect(isSaved(1)).toBe(true)
  })

  it('toggleSave removes a saved course', async () => {
    const { toggleSave, isSaved } = await getComposable()
    toggleSave(course(1))
    toggleSave(course(1))
    expect(isSaved(1)).toBe(false)
  })

  it('savedCourseIds reflects saved courses', async () => {
    const { toggleSave, savedCourseIds } = await getComposable()
    toggleSave(course(1))
    toggleSave(course(2))
    expect(savedCourseIds.value.has(1)).toBe(true)
    expect(savedCourseIds.value.has(2)).toBe(true)
    expect(savedCourseIds.value.has(3)).toBe(false)
  })

  it('savedCourses returns sorted Course objects', async () => {
    const { toggleSave, savedCourses } = await getComposable()
    toggleSave(course(2))
    toggleSave(course(1))
    expect(savedCourses.value[0]?.id).toBe(2)
    expect(savedCourses.value[1]?.id).toBe(1)
  })

  it('moveUp swaps course order with predecessor', async () => {
    const { toggleSave, moveUp, savedCourses } = await getComposable()
    toggleSave(course(1))
    toggleSave(course(2))
    moveUp(2)
    expect(savedCourses.value[0]?.id).toBe(2)
    expect(savedCourses.value[1]?.id).toBe(1)
  })

  it('moveUp does nothing when course is already first', async () => {
    const { toggleSave, moveUp, savedCourses } = await getComposable()
    toggleSave(course(1))
    toggleSave(course(2))
    moveUp(1)
    expect(savedCourses.value[0]?.id).toBe(1)
  })

  it('moveDown swaps course order with successor', async () => {
    const { toggleSave, moveDown, savedCourses } = await getComposable()
    toggleSave(course(1))
    toggleSave(course(2))
    moveDown(1)
    expect(savedCourses.value[0]?.id).toBe(2)
    expect(savedCourses.value[1]?.id).toBe(1)
  })

  it('moveDown does nothing when course is already last', async () => {
    const { toggleSave, moveDown, savedCourses } = await getComposable()
    toggleSave(course(1))
    toggleSave(course(2))
    moveDown(2)
    expect(savedCourses.value[1]?.id).toBe(2)
  })

  it('persists entries and restores them as snapshots on a fresh load', async () => {
    const first = await getComposable()
    first.toggleSave(course(2))
    first.toggleSave(course(1))
    await nextTick()

    vi.resetModules()
    storeCourses.value = []
    const { savedCourses, isSaved } = await getComposable()
    expect(isSaved(1)).toBe(true)
    expect(savedCourses.value.map(c => c.id)).toEqual([2, 1])
    expect(savedCourses.value[1]).toMatchObject({ name: '演算法', teacher: '王老師', time: '一3 / 一4' })
  })

  it('prefers the loaded course over its snapshot', async () => {
    const { toggleSave, savedCourses } = await getComposable()
    toggleSave(course(1))
    storeCourses.value = [{ ...course(1), name: '演算法（新）' }]
    expect(savedCourses.value[0]?.name).toBe('演算法（新）')
  })

  it('ignores malformed or duplicated stored entries', async () => {
    localStorage.setItem(SAVED_COURSES_STORAGE_KEY, JSON.stringify([
      { courseId: 1, name: '演算法', teacher: '王老師' },
      { courseId: 1, name: '重複', teacher: '王老師' },
      { courseId: 'x', name: 1 },
      null,
    ]))
    const { savedCourses } = await getComposable()
    expect(savedCourses.value.map(c => c.name)).toEqual(['演算法'])
  })

  it('treats non-JSON storage as an empty list', async () => {
    localStorage.setItem(SAVED_COURSES_STORAGE_KEY, '{oops')
    const { savedCourses } = await getComposable()
    expect(savedCourses.value).toEqual([])
  })
})
