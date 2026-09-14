import type { CourseComment } from '@/types'

/** 排序基準（互斥二選一） */
export type ReviewSortBasis = 'popularity' | 'semester'

export interface ReviewSortOptions {
  basis: ReviewSortBasis
  /** 勾選後把有文字內容的評價整批排到前面，再套用 basis */
  textFirst: boolean
}

export const DEFAULT_REVIEW_SORT: ReviewSortOptions = {
  basis: 'popularity',
  textFirst: false,
}

const SEMESTER_PATTERN = /^(\d+)-([12])$/

/**
 * 熱門度 = 讚 + 倒讚。「有讚／倒讚的優先」不需額外條件：
 * 互動數 0 本來就會沉到同一群組的最後。
 */
function engagement(review: CourseComment): number {
  return review.likes + review.dislikes
}

/** spam 的 content 後端已回 null，這裡一併視為沒有文字內容。 */
function hasText(review: CourseComment): boolean {
  return !review.isSpam && !!review.content?.trim()
}

/**
 * `'114-2'` → `1142`，方便直接以數值比大小。
 * 無學期或格式不符的舊資料回 -1，自然沉到最後，也避免 NaN 汙染比較。
 */
export function semesterKey(review: CourseComment): number {
  const match = review.semester?.match(SEMESTER_PATTERN)
  if (!match)
    return -1
  return Number(match[1]) * 10 + Number(match[2])
}

/** 無法解析的日期回 0，視同最舊，避免 NaN 汙染比較。 */
export function timeKey(review: CourseComment): number {
  const time = new Date(review.date).getTime()
  return Number.isNaN(time) ? 0 : time
}

/**
 * 依所選基準排序歷史評價，不修改傳入陣列。
 *
 * 比較順序：文字優先（若開啟）→ 開課學期（若為該基準）→ 熱門度 → 填寫時間 → id。
 * 最後以 id 收尾是為了讓順序 deterministic，不依賴 sort 的穩定性。
 */
export function sortReviews(
  reviews: CourseComment[],
  { basis, textFirst }: ReviewSortOptions,
): CourseComment[] {
  return reviews.toSorted((a, b) => {
    if (textFirst) {
      const byText = Number(hasText(b)) - Number(hasText(a))
      if (byText !== 0)
        return byText
    }

    if (basis === 'semester') {
      const bySemester = semesterKey(b) - semesterKey(a)
      if (bySemester !== 0)
        return bySemester
    }

    const byEngagement = engagement(b) - engagement(a)
    if (byEngagement !== 0)
      return byEngagement

    const byTime = timeKey(b) - timeKey(a)
    if (byTime !== 0)
      return byTime

    return b.id - a.id
  })
}
