import type { Course } from '@/types'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/stores/useCourseStore', () => ({
  useCourseStore: vi.fn(() => ({
    courses: [
      { id: 1, name: '演算法', teacher: '王老師' },
      { id: 2, name: '資料結構', teacher: '李老師' },
      { id: 3, name: '作業系統', teacher: '張老師' },
    ] as Course[],
  })),
}))

describe('useSavedCourses', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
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
    toggleSave(1)
    expect(isSaved(1)).toBe(true)
  })

  it('toggleSave removes a saved course', async () => {
    const { toggleSave, isSaved } = await getComposable()
    toggleSave(1)
    toggleSave(1)
    expect(isSaved(1)).toBe(false)
  })

  it('savedCourseIds reflects saved courses', async () => {
    const { toggleSave, savedCourseIds } = await getComposable()
    toggleSave(1)
    toggleSave(2)
    expect(savedCourseIds.value.has(1)).toBe(true)
    expect(savedCourseIds.value.has(2)).toBe(true)
    expect(savedCourseIds.value.has(3)).toBe(false)
  })

  it('savedCourses returns sorted Course objects', async () => {
    const { toggleSave, savedCourses } = await getComposable()
    toggleSave(2)
    toggleSave(1)
    expect(savedCourses.value[0]?.id).toBe(2)
    expect(savedCourses.value[1]?.id).toBe(1)
  })

  it('moveUp swaps course order with predecessor', async () => {
    const { toggleSave, moveUp, savedCourses } = await getComposable()
    toggleSave(1)
    toggleSave(2)
    moveUp(2)
    expect(savedCourses.value[0]?.id).toBe(2)
    expect(savedCourses.value[1]?.id).toBe(1)
  })

  it('moveUp does nothing when course is already first', async () => {
    const { toggleSave, moveUp, savedCourses } = await getComposable()
    toggleSave(1)
    toggleSave(2)
    moveUp(1)
    expect(savedCourses.value[0]?.id).toBe(1)
  })

  it('moveDown swaps course order with successor', async () => {
    const { toggleSave, moveDown, savedCourses } = await getComposable()
    toggleSave(1)
    toggleSave(2)
    moveDown(1)
    expect(savedCourses.value[0]?.id).toBe(2)
    expect(savedCourses.value[1]?.id).toBe(1)
  })

  it('moveDown does nothing when course is already last', async () => {
    const { toggleSave, moveDown, savedCourses } = await getComposable()
    toggleSave(1)
    toggleSave(2)
    moveDown(2)
    expect(savedCourses.value[1]?.id).toBe(2)
  })
})
