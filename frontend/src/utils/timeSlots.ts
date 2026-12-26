/** 中央大學課表的星期與節次，「依時段查詢」與課表共用。 */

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
