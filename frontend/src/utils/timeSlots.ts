/** 中央大學課表的星期與節次，「依時段查詢」與課表共用。 */

import type { Course, TimeSlot } from '@/types'

export interface DayOption {
  label: string
  value: number
}

export interface PeriodOption {
  label: string
  value: string
}

export const WEEKDAYS: DayOption[] = [
  { label: '一', value: 1 },
  { label: '二', value: 2 },
  { label: '三', value: 3 },
  { label: '四', value: 4 },
  { label: '五', value: 5 },
  { label: '六', value: 6 },
]

/** 時段查詢只開放週一到週六；週日只在課表裡有課時才顯示。 */
export const SUNDAY: DayOption = { label: '日', value: 7 }

export const PERIODS: PeriodOption[] = ['0', '1', '2', '3', '4', 'Z', '5', '6', '7', '8', '9', 'A', 'B', 'C']
  .map(value => ({ label: value, value }))

export const PERIOD_TIME_LABELS: Record<string, string> = {
  0: '07:00~08:50',
  1: '08:00~09:50',
  2: '09:00~10:50',
  3: '10:00~11:50',
  4: '11:00~12:50',
  Z: '12:00~13:50',
  5: '13:00~14:50',
  6: '14:00~15:50',
  7: '15:00~16:50',
  8: '16:00~17:50',
  9: '17:00~18:50',
  A: '18:00~19:50',
  B: '19:00~20:50',
  C: '20:00~20:50',
}

const DAY_BY_LABEL = new Map([...WEEKDAYS, SUNDAY].map(d => [d.label, d.value]))
const PERIOD_VALUES = new Set(PERIODS.map(p => p.value))
const TIME_TOKEN_REGEX = /^(\S)\s*(\S+)$/

/**
 * 解析後端的上課時間字串（例如 `一3 / 一4 / 三Z`）。
 * 無法辨識的片段直接略過，不讓單一筆髒資料弄壞整張課表。
 */
export function parseCourseTime(time: string | null | undefined): TimeSlot[] {
  if (!time)
    return []
  const slots: TimeSlot[] = []
  for (const token of time.split('/')) {
    const match = token.trim().match(TIME_TOKEN_REGEX)
    const day = match && DAY_BY_LABEL.get(match[1]!)
    if (day && PERIOD_VALUES.has(match[2]!))
      slots.push({ day, period: match[2]! })
  }
  return slots
}

export function slotKey(day: number, period: string): string {
  return `${day}_${period}`
}

export interface WeeklySchedule {
  /** `slotKey` → 該時段的課程，依已儲存順序排列 */
  cells: Map<string, Course[]>
  /** 沒有可辨識上課時間的課程 */
  unscheduled: Course[]
  hasSunday: boolean
}

export function buildWeeklySchedule(courses: Course[]): WeeklySchedule {
  const cells = new Map<string, Course[]>()
  const unscheduled: Course[] = []
  let hasSunday = false
  for (const course of courses) {
    const slots = parseCourseTime(course.time)
    if (!slots.length) {
      unscheduled.push(course)
      continue
    }
    for (const { day, period } of slots) {
      const key = slotKey(day, period)
      const list = cells.get(key) ?? []
      if (!list.includes(course))
        list.push(course)
      cells.set(key, list)
      hasSunday ||= day === SUNDAY.value
    }
  }
  return { cells, unscheduled, hasSunday }
}
