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
      weeklyHoursTouched: false,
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
      weeklyHoursTouched: false,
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
      weeklyHoursTouched: false,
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

  it('rejects a review with only a semester', () => {
    const result = courseReviewSchema.safeParse({
      semester: '114-1',
      gain: 0,
      highScore: 0,
      easiness: 0,
      teacherStyle: 0,
      weeklyHours: 5,
      weeklyHoursTouched: false,
      textbook: '',
      comment: '',
    })

    expect(result.success).toBe(false)
    if (!result.success)
      expect(result.error.issues[0]?.message).toBe('請至少填寫一項評價內容')
  })

  it('accepts a touched weekly hours slider', () => {
    const result = courseReviewSchema.safeParse({
      semester: '114-1',
      gain: 0,
      highScore: 0,
      easiness: 0,
      teacherStyle: 0,
      weeklyHours: 5,
      weeklyHoursTouched: true,
      textbook: '',
      comment: '',
    })

    expect(result.success).toBe(true)
  })

  it('does not count whitespace-only text as review content', () => {
    const result = courseReviewSchema.safeParse({
      semester: '114-1',
      gain: 0,
      highScore: 0,
      easiness: 0,
      teacherStyle: 0,
      weeklyHours: 5,
      weeklyHoursTouched: false,
      textbook: '  ',
      comment: '\n',
    })

    expect(result.success).toBe(false)
  })

  it('rejects weeklyHours out of range', () => {
    const result = courseReviewSchema.safeParse({
      semester: '114-1',
      gain: 4,
      highScore: 0,
      easiness: 0,
      teacherStyle: 0,
      weeklyHours: 25,
      weeklyHoursTouched: true,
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
