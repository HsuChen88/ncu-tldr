import { describe, expect, it } from 'vitest'
import { answerLabel, questionLabel, reasonLabel, statusLabel } from '../moderationLabels'

describe('moderationLabels', () => {
  it('translates fixed reason codes', () => {
    expect(reasonLabel('accepted')).toBe('通過')
    expect(reasonLabel('irrelevant_or_ad')).toBe('無關內容／廣告')
    expect(reasonLabel('flag:no_substance')).toBe('無實質內容')
    expect(reasonLabel('flag:emotion_only')).toBe('只有情緒')
    expect(reasonLabel('flag:contradicts_same_semester')).toBe('與同學期資料矛盾')
    expect(reasonLabel('manual:accepted')).toBe('人工通過')
    expect(reasonLabel('manual:collapsed')).toBe('人工收合')
  })

  it('translates parameterised reason codes', () => {
    expect(reasonLabel('uncertain:course_related_info')).toBe('不確定：含課程資訊')
    expect(reasonLabel('moderation_failed:jev_timeout')).toBe('審核失敗（jev_timeout）')
  })

  it('falls back to the raw code when unknown', () => {
    expect(reasonLabel('something_new')).toBe('something_new')
    expect(reasonLabel('uncertain:future_question')).toBe('不確定：future_question')
    expect(statusLabel('weird')).toBe('weird')
    expect(answerLabel('maybe')).toBe('maybe')
    expect(questionLabel('x')).toBe('x')
  })

  it('translates statuses, answers and questions', () => {
    expect(statusLabel('needs_review')).toBe('待複核')
    expect(statusLabel('not_required')).toBe('免審')
    expect(answerLabel('unknown')).toBe('無法判定')
    expect(questionLabel('emotion_only')).toBe('只有情緒')
  })
})
