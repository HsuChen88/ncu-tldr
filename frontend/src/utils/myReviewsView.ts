import type { CourseComment } from '@/types'
import { semesterKey, timeKey } from '@/utils/reviewSort'

/** 篩選下拉的「全部」選項；用字串常數避免和課程 ID 0 混淆。 */
export const ALL = 'all' as const

/** 舊資料可能沒有學期，歸到這個群組而不是被篩掉。 */
export const NO_SEMESTER = 'none' as const

export type MyReviewSort = 'date-desc' | 'date-asc' | 'semester-desc' | 'likes-desc'
export type MyReviewLayout = 'card' | 'grid'

export interface MyReviewsViewOptions {
  courseId: number | typeof ALL
  semester: string | typeof ALL
  sort: MyReviewSort
  layout: MyReviewLayout
}

export const DEFAULT_MY_REVIEWS_VIEW: MyReviewsViewOptions = {
  courseId: ALL,
  semester: ALL,
  sort: 'date-desc',
  layout: 'card',
}

export const MY_REVIEW_SORT_OPTIONS: { value: MyReviewSort, label: string }[] = [
  { value: 'date-desc', label: '最新填寫' },
  { value: 'date-asc', label: '最早填寫' },
  { value: 'semester-desc', label: '修課學期（新到舊）' },
  { value: 'likes-desc', label: '讚數最多' },
]

export const MY_REVIEW_LAYOUT_OPTIONS: { value: MyReviewLayout, label: string }[] = [
  { value: 'card', label: '卡片' },
  { value: 'grid', label: '雙欄' },
]

export interface FilterOption<T> {
  value: T
  label: string
  count: number
}

/** 評價標題的格式是 `[學期] 課程名`，去掉學期前綴就拿得回課程名。 */
const TITLE_SEMESTER_PREFIX = /^\[[^\]]*\]\s*/

/**
 * 課程選單只認課程名稱，不顯示課程編號：使用者記得的是課名。
 * courseName 是「我的評價」端點的必回欄位，退回標題與佔位字串只是防呆。
 */
function courseLabel(review: CourseComment): string {
  return review.courseName?.trim()
    || review.title.replace(TITLE_SEMESTER_PREFIX, '').trim()
    || '未命名課程'
}

/** 沒有 courseId 的評價無從篩選，從選單中略過。 */
export function courseOptions(reviews: CourseComment[]): FilterOption<number>[] {
  const byCourse = new Map<number, FilterOption<number>>()

  for (const review of reviews) {
    if (review.courseId == null)
      continue
    const existing = byCourse.get(review.courseId)
    if (existing) {
      existing.count += 1
      continue
    }
    byCourse.set(review.courseId, {
      value: review.courseId,
      label: courseLabel(review),
      count: 1,
    })
  }

  return [...byCourse.values()].sort((a, b) => a.label.localeCompare(b.label, 'zh-Hant'))
}

/** 學期由新到舊，未填學期永遠排在最後。 */
export function semesterOptions(reviews: CourseComment[]): FilterOption<string>[] {
  const bySemester = new Map<string, FilterOption<string>>()

  for (const review of reviews) {
    const value = review.semester?.trim() || NO_SEMESTER
    const existing = bySemester.get(value)
    if (existing) {
      existing.count += 1
      continue
    }
    bySemester.set(value, {
      value,
      label: value === NO_SEMESTER ? '未填學期' : value,
      count: 1,
    })
  }

  return [...bySemester.values()].sort((a, b) => {
    if (a.value === NO_SEMESTER)
      return 1
    if (b.value === NO_SEMESTER)
      return -1
    return b.value.localeCompare(a.value)
  })
}

export function filterReviews(
  reviews: CourseComment[],
  { courseId, semester }: Pick<MyReviewsViewOptions, 'courseId' | 'semester'>,
): CourseComment[] {
  return reviews.filter((review) => {
    if (courseId !== ALL && review.courseId !== courseId)
      return false
    if (semester === ALL)
      return true
    return (review.semester?.trim() || NO_SEMESTER) === semester
  })
}

/**
 * 依所選基準排序，不修改傳入陣列。
 * 每個基準都以 id 收尾，讓順序 deterministic，不依賴 sort 的穩定性。
 */
export function sortMyReviews(reviews: CourseComment[], sort: MyReviewSort): CourseComment[] {
  return reviews.toSorted((a, b) => {
    if (sort === 'date-asc')
      return timeKey(a) - timeKey(b) || a.id - b.id

    if (sort === 'semester-desc') {
      const bySemester = semesterKey(b) - semesterKey(a)
      if (bySemester !== 0)
        return bySemester
    }

    if (sort === 'likes-desc') {
      const byLikes = b.likes - a.likes
      if (byLikes !== 0)
        return byLikes
    }

    return timeKey(b) - timeKey(a) || b.id - a.id
  })
}

/**
 * localStorage 的內容可能是舊版格式或被手動改過，逐欄驗證，
 * 任何一欄不合法就退回該欄預設值，而不是整包丟掉。
 */
export function parseStoredView(raw: unknown): MyReviewsViewOptions {
  if (typeof raw !== 'object' || raw === null)
    return { ...DEFAULT_MY_REVIEWS_VIEW }

  const stored = raw as Partial<Record<keyof MyReviewsViewOptions, unknown>>
  const sort = MY_REVIEW_SORT_OPTIONS.some(o => o.value === stored.sort)
    ? stored.sort as MyReviewSort
    : DEFAULT_MY_REVIEWS_VIEW.sort
  const layout = MY_REVIEW_LAYOUT_OPTIONS.some(o => o.value === stored.layout)
    ? stored.layout as MyReviewLayout
    : DEFAULT_MY_REVIEWS_VIEW.layout

  return {
    courseId: typeof stored.courseId === 'number' ? stored.courseId : ALL,
    semester: typeof stored.semester === 'string' ? stored.semester : ALL,
    sort,
    layout,
  }
}
