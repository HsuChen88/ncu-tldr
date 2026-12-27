export const QUESTION_LABELS: Record<string, string> = {
  comprehensible_substantive: '可理解且有實質內容',
  course_related_info: '含課程資訊',
  emotion_only: '只有情緒',
  irrelevant_or_ad: '無關或廣告',
  contradicts_same_semester: '與同學期資料矛盾',
}

export const STATUS_LABELS: Record<string, string> = {
  pending: '待審',
  accepted: '已通過',
  collapsed: '已收合',
  needs_review: '待複核',
  not_required: '免審',
}

export const ANSWER_LABELS: Record<string, string> = {
  yes: '是',
  no: '否',
  unknown: '無法判定',
}

const REASON_LABELS: Record<string, string> = {
  'accepted': '通過',
  'irrelevant_or_ad': '無關內容／廣告',
  'flag:no_substance': '無實質內容',
  'flag:emotion_only': '只有情緒',
  'flag:contradicts_same_semester': '與同學期資料矛盾',
  'manual:accepted': '人工通過',
  'manual:collapsed': '人工收合',
}

function labelFrom(map: Record<string, string>, key: string): string {
  return map[key] ?? key
}

export function statusLabel(status: string): string {
  return labelFrom(STATUS_LABELS, status)
}

export function answerLabel(answer: string): string {
  return labelFrom(ANSWER_LABELS, answer)
}

export function questionLabel(question: string): string {
  return labelFrom(QUESTION_LABELS, question)
}

export function reasonLabel(code: string): string {
  const known = REASON_LABELS[code]
  if (known)
    return known
  if (code.startsWith('uncertain:'))
    return `不確定：${questionLabel(code.slice('uncertain:'.length))}`
  if (code.startsWith('moderation_failed:'))
    return `審核失敗（${code.slice('moderation_failed:'.length)}）`
  return code
}
