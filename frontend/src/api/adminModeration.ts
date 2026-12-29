import { request } from './client'

export type ReviewStatus = 'pending' | 'accepted' | 'collapsed' | 'needs_review' | 'not_required'
export type ManualDecisionStatus = 'accepted' | 'collapsed'
export type CreditSuggestionStatus = 'suggested' | 'confirmed' | 'rejected' | 'revoked'
export type JevAnswer = 'yes' | 'no' | 'unknown'

export interface Judgment {
  answer: JevAnswer
  confidence: number
  reason?: string
}

/** Keys are the snake_case Jev question ids (the dict is stored as-is, not aliased). */
export type Judgments = Record<string, Judgment>

export interface ModerationJob {
  id: number
  reviewVersion: number
  status: string
  attempts: number
  outcome: string | null
  reasons: string[] | null
  judgments: Judgments | null
  errorCode: string | null
  modelVersion: string | null
  questionSetVersion: string | null
  ruleVersion: string | null
  finishedAt: string | null
  createdAt: string
  startedAt: string | null
  durationMs: number | null
  promptTokens: number | null
  completionTokens: number | null
  estimatedCostUsd: number | null
}

export interface ReviewModerationItem {
  reviewId: number
  courseId: number
  courseTitle: string
  userId: string | null
  userDisplayName: string | null
  version: number
  status: ReviewStatus
  reasons: string[] | null
  moderatedVersion: number | null
  moderatedAt: string | null
  semester: string
  content: string | null
  latestJob: ModerationJob | null
  revokedSuggestionIds: number[]
  rejectedSuggestionIds: number[]
  createdAt: string
  updatedAt: string
}

export interface ReviewModerationPage {
  items: ReviewModerationItem[]
  total: number
}

export interface CreditSuggestion {
  id: number
  userId: string
  userDisplayName: string | null
  reviewId: number
  reviewVersion: number
  courseId: number
  courseTitle: string
  reviewContent: string | null
  reasonCodes: string[]
  status: CreditSuggestionStatus
  decidedByUserId: string | null
  decidedAt: string | null
  decisionNote: string | null
  revokedByUserId: string | null
  revokedAt: string | null
  revokeReason: string | null
  createdAt: string
}

export interface CreditSuggestionPage {
  items: CreditSuggestion[]
  total: number
}

export interface UserCredit {
  confirmedPenalties: number
  suggestedPenalties: number
  /** 起始 100，每筆確認的扣分建議扣 20，下限 0 */
  creditScore: number
  pointsBalance: number
}

export interface ModerationStats {
  days: number
  reviewStatusCounts: { pending: number, accepted: number, collapsed: number, needsReview: number, notRequired: number }
  jobStatusCounts: { pending: number, running: number, succeeded: number, failed: number, superseded: number }
  creditSuggestionCounts: { suggested: number, confirmed: number, rejected: number, revoked: number }
  window: {
    jobsFinished: number
    succeeded: number
    failed: number
    retriedJobs: number
    avgDurationMs: number | null
    promptTokens: number
    completionTokens: number
    estimatedCostUsd: number
    manualDecisions: number
  }
  totals: { jobsFinished: number, promptTokens: number, estimatedCostUsd: number }
  daily: DailyStat[]
  errorCodes: { code: string, count: number }[]
  versions: { modelVersion: string | null, ruleVersion: string | null, questionSetVersion: string | null, count: number }[]
}

export interface DailyStat {
  date: string
  accepted: number
  collapsed: number
  needsReview: number
  failed: number
  estimatedCostUsd: number
}

export interface ModerationAction {
  id: number
  reviewVersion: number
  jobId: number | null
  actorUserId: string | null
  actorDisplayName: string | null
  fromStatus: string
  toStatus: string
  note: string | null
  createdAt: string
}

export interface ReviewHistory {
  review: ReviewModerationItem
  jobs: ModerationJob[]
  actions: ModerationAction[]
  creditSuggestions: CreditSuggestion[]
}

export interface ListReviewsQuery {
  status?: ReviewStatus
  courseId?: number
  limit?: number
  offset?: number
}

export interface ListCreditSuggestionsQuery {
  status?: CreditSuggestionStatus
  limit?: number
  offset?: number
}

const BASE = '/api/v1/admin'

export async function listReviewModeration(query: ListReviewsQuery = {}): Promise<ReviewModerationPage> {
  const params = new URLSearchParams()
  params.set('status', query.status ?? 'needs_review')
  if (query.courseId !== undefined)
    params.set('courseId', String(query.courseId))
  params.set('limit', String(query.limit ?? 25))
  params.set('offset', String(query.offset ?? 0))
  return await request<ReviewModerationPage>(`${BASE}/review-moderation?${params.toString()}`)
}

export async function decideReviewModeration(
  reviewId: number,
  payload: { status: ManualDecisionStatus, reviewVersion: number, note?: string | null },
): Promise<ReviewModerationItem> {
  return await request<ReviewModerationItem>(`${BASE}/review-moderation/${reviewId}/decision`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function getModerationStats(days = 14): Promise<ModerationStats> {
  return await request<ModerationStats>(`${BASE}/review-moderation/stats?days=${days}`)
}

export async function getReviewHistory(reviewId: number): Promise<ReviewHistory> {
  return await request<ReviewHistory>(`${BASE}/review-moderation/${reviewId}/history`)
}

export async function listCreditSuggestions(query: ListCreditSuggestionsQuery = {}): Promise<CreditSuggestionPage> {
  const params = new URLSearchParams()
  params.set('status', query.status ?? 'suggested')
  params.set('limit', String(query.limit ?? 25))
  params.set('offset', String(query.offset ?? 0))
  return await request<CreditSuggestionPage>(`${BASE}/credit-suggestions?${params.toString()}`)
}

export async function confirmCreditSuggestion(id: number, note?: string | null): Promise<CreditSuggestion> {
  return await request<CreditSuggestion>(`${BASE}/credit-suggestions/${id}/confirm`, {
    method: 'POST',
    body: JSON.stringify({ note: note || null }),
  })
}

export async function rejectCreditSuggestion(id: number, note?: string | null): Promise<CreditSuggestion> {
  return await request<CreditSuggestion>(`${BASE}/credit-suggestions/${id}/reject`, {
    method: 'POST',
    body: JSON.stringify({ note: note || null }),
  })
}

export async function revokeCreditSuggestion(id: number, reason: string): Promise<CreditSuggestion> {
  return await request<CreditSuggestion>(`${BASE}/credit-suggestions/${id}/revoke`, {
    method: 'POST',
    body: JSON.stringify({ reason }),
  })
}

export async function getUserCredit(userId: string): Promise<UserCredit> {
  return await request<UserCredit>(`${BASE}/users/${userId}/credit`)
}
