import type { CourseComment } from '@/types'
import { describe, expect, it } from 'vitest'
import {
  ALL,
  courseOptions,
  DEFAULT_MY_REVIEWS_VIEW,
  filterReviews,
  NO_SEMESTER,
  parseStoredView,
  semesterOptions,
  sortMyReviews,
} from '@/utils/myReviewsView'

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

describe('courseOptions', () => {
  it('lists each course once with its review count', () => {
    const options = courseOptions([
      makeReview({ id: 1, courseId: 7, courseName: '資料結構' }),
      makeReview({ id: 2, courseId: 7, courseName: '資料結構' }),
      makeReview({ id: 3, courseId: 9, courseName: '演算法' }),
    ])

    expect(options).toEqual([
      { value: 7, label: '資料結構', count: 2 },
      { value: 9, label: '演算法', count: 1 },
    ])
  })

  it('recovers the course name from the title when the field is missing', () => {
    const options = courseOptions([
      makeReview({ id: 1, courseId: 7, title: '[114-1] 資料結構' }),
    ])

    expect(options[0].label).toBe('資料結構')
  })

  it('never falls back to the course id', () => {
    const options = courseOptions([makeReview({ id: 1, courseId: 7, title: '' })])

    expect(options[0].label).toBe('未命名課程')
  })

  it('skips reviews without a course id because they cannot be filtered', () => {
    expect(courseOptions([makeReview({ id: 1 })])).toEqual([])
  })
})

describe('semesterOptions', () => {
  it('orders semesters from newest to oldest and sinks unlabelled ones', () => {
    const options = semesterOptions([
      makeReview({ id: 1, semester: null }),
      makeReview({ id: 2, semester: '113-2' }),
      makeReview({ id: 3, semester: '114-1' }),
      makeReview({ id: 4, semester: '113-2' }),
    ])

    expect(options).toEqual([
      { value: '114-1', label: '114-1', count: 1 },
      { value: '113-2', label: '113-2', count: 2 },
      { value: NO_SEMESTER, label: '未填學期', count: 1 },
    ])
  })
})

describe('filterReviews', () => {
  const reviews = [
    makeReview({ id: 1, courseId: 7, semester: '114-1' }),
    makeReview({ id: 2, courseId: 7, semester: '113-2' }),
    makeReview({ id: 3, courseId: 9, semester: '114-1' }),
    makeReview({ id: 4, courseId: 9, semester: null }),
  ]

  it('keeps everything when both filters are set to all', () => {
    expect(ids(filterReviews(reviews, { courseId: ALL, semester: ALL }))).toEqual([1, 2, 3, 4])
  })

  it('narrows by course and semester together', () => {
    expect(ids(filterReviews(reviews, { courseId: 7, semester: '114-1' }))).toEqual([1])
  })

  it('matches reviews with no semester through the dedicated bucket', () => {
    expect(ids(filterReviews(reviews, { courseId: ALL, semester: NO_SEMESTER }))).toEqual([4])
  })
})

describe('sortMyReviews', () => {
  it('orders by submission time in both directions', () => {
    const reviews = [
      makeReview({ id: 1, date: '2026-01-01T00:00:00' }),
      makeReview({ id: 2, date: '2026-03-01T00:00:00' }),
      makeReview({ id: 3, date: '2026-02-01T00:00:00' }),
    ]

    expect(ids(sortMyReviews(reviews, 'date-desc'))).toEqual([2, 3, 1])
    expect(ids(sortMyReviews(reviews, 'date-asc'))).toEqual([1, 3, 2])
  })

  it('orders by semester and sinks reviews with none', () => {
    const reviews = [
      makeReview({ id: 1, semester: null }),
      makeReview({ id: 2, semester: '113-1' }),
      makeReview({ id: 3, semester: '114-2' }),
    ]

    expect(ids(sortMyReviews(reviews, 'semester-desc'))).toEqual([3, 2, 1])
  })

  it('ranks by likes alone, ignoring dislikes', () => {
    const reviews = [
      makeReview({ id: 1, likes: 1, dislikes: 9 }),
      makeReview({ id: 2, likes: 4, dislikes: 0 }),
    ]

    expect(ids(sortMyReviews(reviews, 'likes-desc'))).toEqual([2, 1])
  })

  it('falls back to the newest submission when the basis ties', () => {
    const reviews = [
      makeReview({ id: 1, likes: 2, date: '2026-01-01T00:00:00' }),
      makeReview({ id: 2, likes: 2, date: '2026-05-01T00:00:00' }),
    ]

    expect(ids(sortMyReviews(reviews, 'likes-desc'))).toEqual([2, 1])
  })

  it('keeps the order deterministic when every key ties', () => {
    const reviews = [makeReview({ id: 1 }), makeReview({ id: 3 }), makeReview({ id: 2 })]

    expect(ids(sortMyReviews(reviews, 'date-desc'))).toEqual([3, 2, 1])
    expect(ids(sortMyReviews(reviews, 'date-asc'))).toEqual([1, 2, 3])
  })

  it('does not mutate the input array', () => {
    const reviews = [makeReview({ id: 1 }), makeReview({ id: 2, likes: 5 })]

    sortMyReviews(reviews, 'likes-desc')

    expect(ids(reviews)).toEqual([1, 2])
  })
})

describe('parseStoredView', () => {
  it('restores a complete stored preference', () => {
    expect(parseStoredView({
      courseId: 7,
      semester: '114-1',
      sort: 'likes-desc',
      layout: 'grid',
    })).toEqual({ courseId: 7, semester: '114-1', sort: 'likes-desc', layout: 'grid' })
  })

  it('replaces only the invalid fields instead of dropping the whole preference', () => {
    expect(parseStoredView({ courseId: '7', sort: '按讚', layout: 'grid' })).toEqual({
      ...DEFAULT_MY_REVIEWS_VIEW,
      layout: 'grid',
    })
  })

  it('drops a layout that no longer exists, such as the retired compact one', () => {
    expect(parseStoredView({ ...DEFAULT_MY_REVIEWS_VIEW, layout: 'compact' }).layout).toBe('card')
  })

  it('falls back to the defaults for anything that is not an object', () => {
    expect(parseStoredView(null)).toEqual(DEFAULT_MY_REVIEWS_VIEW)
    expect(parseStoredView('card')).toEqual(DEFAULT_MY_REVIEWS_VIEW)
  })
})
