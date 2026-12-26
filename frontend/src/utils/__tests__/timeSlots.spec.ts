import type { Course } from '@/types'
import { describe, expect, it } from 'vitest'
import { buildWeeklySchedule, parseCourseTime } from '../timeSlots'

const course = (id: number, time?: string): Course => ({ id, name: `課程 ${id}`, teacher: '老師', tags: [], time })

describe('parseCourseTime', () => {
  it('parses the backend day-period format', () => {
    expect(parseCourseTime('一3 / 一4 / 三Z / 日C')).toEqual([
      { day: 1, period: '3' },
      { day: 1, period: '4' },
      { day: 3, period: 'Z' },
      { day: 7, period: 'C' },
    ])
  })

  it('skips unknown tokens and empty input', () => {
    expect(parseCourseTime('一3 / 八2 / 二X / 隨時')).toEqual([{ day: 1, period: '3' }])
    expect(parseCourseTime(undefined)).toEqual([])
    expect(parseCourseTime('')).toEqual([])
  })
})

describe('buildWeeklySchedule', () => {
  it('places courses in slots in saved order and flags conflicts', () => {
    const a = course(1, '一3 / 一4')
    const b = course(2, '一4')
    const { cells, unscheduled, hasSunday } = buildWeeklySchedule([a, b])
    expect(cells.get('1_3')).toEqual([a])
    expect(cells.get('1_4')).toEqual([a, b])
    expect(unscheduled).toEqual([])
    expect(hasSunday).toBe(false)
  })

  it('collects courses without a usable time and detects Sunday', () => {
    const none = course(1)
    const sunday = course(2, '日2')
    const { unscheduled, hasSunday } = buildWeeklySchedule([none, sunday])
    expect(unscheduled).toEqual([none])
    expect(hasSunday).toBe(true)
  })

  it('does not list a course twice for a repeated slot', () => {
    const a = course(1, '一3 / 一3')
    expect(buildWeeklySchedule([a]).cells.get('1_3')).toEqual([a])
  })
})
