import type { CourseComment } from '@/types'
import { describe, expect, it } from 'vitest'
import { DEFAULT_REVIEW_SORT, sortReviews } from '@/utils/reviewSort'

function makeReview(overrides: Partial<CourseComment> & { id: number }): CourseComment {
  return {
    user: '匿名',
    title: '修課心得',
    content: '',
    date: '2026-01-01T00:00:00',
    likes: 0,
    dislikes: 0,
    ...overrides,
  }
}

function ids(reviews: CourseComment[]): number[] {
  return reviews.map(r => r.id)
}

describe('sortReviews - 預設熱門度', () => {
  it('puts reviews with reactions first, ranked by likes plus dislikes', () => {
    const reviews = [
      makeReview({ id: 1, likes: 0, dislikes: 0 }),
      makeReview({ id: 2, likes: 1, dislikes: 0 }),
      makeReview({ id: 3, likes: 2, dislikes: 3 }),
    ]

    expect(ids(sortReviews(reviews, DEFAULT_REVIEW_SORT))).toEqual([3, 2, 1])
  })

  it('falls back to the newest submission when engagement ties', () => {
    const reviews = [
      makeReview({ id: 1, date: '2026-01-01T00:00:00' }),
      makeReview({ id: 2, date: '2026-03-01T00:00:00' }),
      makeReview({ id: 3, date: '2026-02-01T00:00:00' }),
    ]

    expect(ids(sortReviews(reviews, DEFAULT_REVIEW_SORT))).toEqual([2, 3, 1])
  })

  it('ranks engagement above recency', () => {
    const reviews = [
      makeReview({ id: 1, date: '2026-06-01T00:00:00', likes: 0, dislikes: 0 }),
      makeReview({ id: 2, date: '2020-01-01T00:00:00', likes: 0, dislikes: 1 }),
    ]

    expect(ids(sortReviews(reviews, DEFAULT_REVIEW_SORT))).toEqual([2, 1])
  })
})

describe('sortReviews - 依開課學期', () => {
  const options = { basis: 'semester' as const, textFirst: false }

  it('orders semesters from newest to oldest', () => {
    const reviews = [
      makeReview({ id: 1, semester: '113-1' }),
      makeReview({ id: 2, semester: '114-2' }),
      makeReview({ id: 3, semester: '114-1' }),
    ]

    expect(ids(sortReviews(reviews, options))).toEqual([2, 3, 1])
  })

  it('falls back to popularity within the same semester', () => {
    const reviews = [
      makeReview({ id: 1, semester: '114-1', likes: 0, dislikes: 0 }),
      makeReview({ id: 2, semester: '114-1', likes: 3, dislikes: 1 }),
      makeReview({ id: 3, semester: '114-1', likes: 1, dislikes: 0 }),
    ]

    expect(ids(sortReviews(reviews, options))).toEqual([2, 3, 1])
  })

  it('sinks reviews with a missing or malformed semester to the end', () => {
    const reviews = [
      makeReview({ id: 1, semester: null, likes: 9 }),
      makeReview({ id: 2, semester: '不是學期', likes: 9 }),
      makeReview({ id: 3, semester: '108-1' }),
    ]

    expect(ids(sortReviews(reviews, options))).toEqual([3, 2, 1])
  })
})

describe('sortReviews - 附上文字內容優先', () => {
  it('lifts reviews with text above the rest, whatever the basis', () => {
    const reviews = [
      makeReview({ id: 1, content: '', likes: 10 }),
      makeReview({ id: 2, content: '   ', likes: 10 }),
      makeReview({ id: 3, content: '課程很棒', likes: 0 }),
    ]

    expect(ids(sortReviews(reviews, { basis: 'popularity', textFirst: true }))).toEqual([3, 2, 1])
    expect(ids(sortReviews(reviews, { basis: 'semester', textFirst: true }))).toEqual([3, 2, 1])
  })

  it('still applies the basis inside each group', () => {
    const reviews = [
      makeReview({ id: 1, content: '舊學期心得', semester: '110-1' }),
      makeReview({ id: 2, content: '', semester: '114-1' }),
      makeReview({ id: 3, content: '新學期心得', semester: '114-2' }),
    ]

    expect(ids(sortReviews(reviews, { basis: 'semester', textFirst: true }))).toEqual([3, 1, 2])
  })

  it('treats spam as having no text because its content is withheld', () => {
    const reviews = [
      makeReview({ id: 1, content: '', isSpam: true, likes: 5 }),
      makeReview({ id: 2, content: '正常心得' }),
    ]

    expect(ids(sortReviews(reviews, { basis: 'popularity', textFirst: true }))).toEqual([2, 1])
  })
})

describe('sortReviews - 其他', () => {
  it('does not mutate the input array', () => {
    const reviews = [makeReview({ id: 1 }), makeReview({ id: 2, likes: 5 })]
    const snapshot = ids(reviews)

    sortReviews(reviews, DEFAULT_REVIEW_SORT)

    expect(ids(reviews)).toEqual(snapshot)
  })

  it('keeps the order deterministic when every key ties', () => {
    const reviews = [makeReview({ id: 1 }), makeReview({ id: 3 }), makeReview({ id: 2 })]

    expect(ids(sortReviews(reviews, DEFAULT_REVIEW_SORT))).toEqual([3, 2, 1])
  })

  it('treats an unparsable date as the oldest rather than poisoning the comparison', () => {
    const reviews = [
      makeReview({ id: 1, date: '不是日期' }),
      makeReview({ id: 2, date: '2020-01-01T00:00:00' }),
    ]

    expect(ids(sortReviews(reviews, DEFAULT_REVIEW_SORT))).toEqual([2, 1])
  })
})
