import type { Course } from '@/types'
import { computed, ref, watch } from 'vue'
import { useCourseStore } from '@/stores/useCourseStore'

/**
 * 已儲存課程的快照。只留課表與清單需要的欄位，讓課程不在目前搜尋結果
 * （或重新整理後尚未載入）時，清單與課表仍能顯示課名、教師與上課時間。
 * 陣列順序即使用者排定的優先順序。
 */
export interface SavedCourseEntry {
  courseId: number
  name: string
  teacher: string
  time?: string
}

export const SAVED_COURSES_STORAGE_KEY = 'ncu-tldr:saved-courses'

function isEntry(value: unknown): value is SavedCourseEntry {
  if (typeof value !== 'object' || value === null)
    return false
  const v = value as Record<string, unknown>
  return Number.isInteger(v.courseId)
    && typeof v.name === 'string'
    && typeof v.teacher === 'string'
    && (v.time === undefined || typeof v.time === 'string')
}

/** localStorage 可能被停用、或內容是舊格式／被手動改過，讀不到就當作空清單。 */
function load(): SavedCourseEntry[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(SAVED_COURSES_STORAGE_KEY) ?? '[]')
    if (!Array.isArray(parsed))
      return []
    const seen = new Set<number>()
    return parsed.filter((entry): entry is SavedCourseEntry => {
      if (!isEntry(entry) || seen.has(entry.courseId))
        return false
      seen.add(entry.courseId)
      return true
    })
  }
  catch {
    return []
  }
}

function persist(entries: SavedCourseEntry[]) {
  try {
    localStorage.setItem(SAVED_COURSES_STORAGE_KEY, JSON.stringify(entries))
  }
  catch {
    // 隱私模式或空間不足：本次瀏覽仍保有記憶體中的清單。
  }
}

function toEntry(course: Course): SavedCourseEntry {
  return { courseId: course.id, name: course.name, teacher: course.teacher, time: course.time }
}

const savedEntries = ref<SavedCourseEntry[]>(load())
watch(savedEntries, persist, { deep: true })

export function useSavedCourses() {
  const courseStore = useCourseStore()

  /** 優先用目前載入的完整課程資料，找不到才退回快照。 */
  const savedCourses = computed<Course[]>(() =>
    savedEntries.value.map(entry =>
      courseStore.courses.find(c => c.id === entry.courseId)
      ?? { id: entry.courseId, name: entry.name, teacher: entry.teacher, tags: [], time: entry.time },
    ),
  )

  const savedCourseIds = computed(() =>
    new Set(savedEntries.value.map(e => e.courseId)),
  )

  function isSaved(courseId: number): boolean {
    return savedCourseIds.value.has(courseId)
  }

  function toggleSave(course: Course) {
    const idx = savedEntries.value.findIndex(e => e.courseId === course.id)
    if (idx >= 0)
      savedEntries.value.splice(idx, 1)
    else
      savedEntries.value.push(toEntry(course))
  }

  function swap(i: number, j: number) {
    const next = [...savedEntries.value]
    ;[next[i], next[j]] = [next[j]!, next[i]!]
    savedEntries.value = next
  }

  function moveUp(courseId: number) {
    const idx = savedEntries.value.findIndex(e => e.courseId === courseId)
    if (idx > 0)
      swap(idx, idx - 1)
  }

  function moveDown(courseId: number) {
    const idx = savedEntries.value.findIndex(e => e.courseId === courseId)
    if (idx >= 0 && idx < savedEntries.value.length - 1)
      swap(idx, idx + 1)
  }

  return {
    savedCourses,
    savedCourseIds,
    isSaved,
    toggleSave,
    moveUp,
    moveDown,
  }
}
