import { describe, expect, it } from 'vitest'
import { courseReviewSchema } from '@/schemas'

describe('course review schema', () => {
  it('accepts payload with semester and at least one star', () => {
    const result = courseReviewSchema.safeParse({
      semester: '114-1',
      gain: 4,
      highScore: 0,
      easiness: 0,
      teacherStyle: 0,
      weeklyHours: 5,
      textbook: '',
      comment: '',
    })

    expect(result.success).toBe(true)
  })

  it('accepts payload with textbook only (no stars)', () => {
    const result = courseReviewSchema.safeParse({
      semester: '114-1',
      gain: 0,
      highScore: 0,
      easiness: 0,
      teacherStyle: 0,
      weeklyHours: 5,
      textbook: '自編講義',
      comment: '',
    })

    expect(result.success).toBe(true)
  })

  it('rejects missing semester', () => {
    const result = courseReviewSchema.safeParse({
      semester: '',
      gain: 4,
      highScore: 0,
      easiness: 0,
      teacherStyle: 0,
      weeklyHours: 5,
      textbook: '',
      comment: '',
    })

    expect(result.success).toBe(false)
    if (result.success) {
      return
    }

    const hasExpectedIssue = result.error.issues.some(issue =>
      issue.path[0] === 'semester' && issue.message === '請選擇修課學期',
    )
    expect(hasExpectedIssue).toBe(true)
  })

  it('accepts payload with all zeros and no text (no cross-field validation)', () => {
    const result = courseReviewSchema.safeParse({
      semester: '114-1',
      gain: 0,
      highScore: 0,
      easiness: 0,
      teacherStyle: 0,
      weeklyHours: 5,
      textbook: '',
      comment: '',
    })

    expect(result.success).toBe(true)
  })

  it('rejects weeklyHours out of range', () => {
    const result = courseReviewSchema.safeParse({
      semester: '114-1',
      gain: 4,
      highScore: 0,
      easiness: 0,
      teacherStyle: 0,
      weeklyHours: 25,
      textbook: '',
      comment: '',
    })

    expect(result.success).toBe(false)
    if (result.success) {
      return
    }

    const hasExpectedIssue = result.error.issues.some(issue => issue.path[0] === 'weeklyHours')
    expect(hasExpectedIssue).toBe(true)
  })
})
