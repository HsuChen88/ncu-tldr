import { request } from './client'

export type CreditReasonCode = 'penalty' | 'admin_adjustment'

export interface CreditEntry {
  id: number
  userId: string
  userDisplayName: string | null
  reasonCode: CreditReasonCode
  /** 管理員要求的增減；撤銷紀錄為原紀錄實際增減的相反數 */
  requestedDelta: number
  /** 封頂後實際生效的增減 */
  appliedDelta: number
  scoreAfter: number
  suggestionId: number | null
  reviewId: number | null
  /** 非 null 表示這筆是撤銷紀錄，指向被撤銷的紀錄 */
  reversesEntryId: number | null
  /** 是否已被撤銷；撤銷紀錄本身一律為 false */
  isReversed: boolean
  note: string | null
  createdByUserId: string | null
  createdByDisplayName: string | null
  createdAt: string
}

export interface CreditEntryPage {
  items: CreditEntry[]
  total: number
}

export interface CreditUser {
  userId: string
  displayName: string
  email: string
  isActive: boolean
  creditScore: number
  confirmedPenalties: number
  suggestedPenalties: number
  lastChangedAt: string | null
  createdAt: string
}

export interface CreditUserPage {
  items: CreditUser[]
  total: number
}

export const CREDIT_SCORE_MAX = 100

export async function listCreditUsers(query: { q?: string, limit?: number, offset?: number } = {}): Promise<CreditUserPage> {
  const params = new URLSearchParams()
  if (query.q)
    params.set('q', query.q)
  params.set('limit', String(query.limit ?? 25))
  params.set('offset', String(query.offset ?? 0))
  return await request<CreditUserPage>(`/api/v1/admin/credit/users?${params.toString()}`)
}

export async function getCreditUser(userId: string): Promise<CreditUser> {
  return await request<CreditUser>(`/api/v1/admin/credit/users/${userId}`)
}

export async function adjustCredit(userId: string, delta: number, reason: string): Promise<CreditEntry> {
  return await request<CreditEntry>(`/api/v1/admin/credit/users/${userId}/adjustments`, {
    method: 'POST',
    body: JSON.stringify({ delta, reason }),
  })
}

export async function listCreditLedger(query: { userId?: string, limit?: number, offset?: number } = {}): Promise<CreditEntryPage> {
  const params = new URLSearchParams()
  if (query.userId)
    params.set('userId', query.userId)
  params.set('limit', String(query.limit ?? 25))
  params.set('offset', String(query.offset ?? 0))
  return await request<CreditEntryPage>(`/api/v1/admin/credit/ledger?${params.toString()}`)
}

export async function revokeCreditEntry(id: number, reason: string): Promise<CreditEntry> {
  return await request<CreditEntry>(`/api/v1/admin/credit/ledger/${id}/revoke`, {
    method: 'POST',
    body: JSON.stringify({ reason }),
  })
}
