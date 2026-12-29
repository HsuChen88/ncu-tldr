import { request } from './client'

export type PointReasonCode = 'review_base' | 'review_specific' | 'first_writer' | 'shop_purchase'
export type PointRevokeSource = 'system' | 'admin'

export interface PointEntry {
  id: number
  amount: number
  reasonCode: PointReasonCode
  reviewId: number | null
  reviewVersion: number | null
  courseId: number | null
  courseTitle: string | null
  /** 非 null 表示這筆是撤銷紀錄，指向被撤銷的發放紀錄 */
  reversesEntryId: number | null
  revokeSource: PointRevokeSource | null
  /** 發放紀錄是否已被撤銷；撤銷紀錄本身一律為 false */
  isRevoked: boolean
  createdAt: string
}

export interface AdminPointEntry extends PointEntry {
  userId: string
  userDisplayName: string | null
  note: string | null
  createdByUserId: string | null
}

export interface AdminPointEntryPage {
  items: AdminPointEntry[]
  total: number
}

export interface MyPoints {
  balance: number
  entries: PointEntry[]
  total: number
}

export interface ListPointLedgerQuery {
  userId?: string
  reviewId?: number
  limit?: number
  offset?: number
}

export async function getMyPoints(limit = 50, offset = 0): Promise<MyPoints> {
  return await request<MyPoints>(`/api/v1/auth/me/points?limit=${limit}&offset=${offset}`)
}

export async function listPointLedger(query: ListPointLedgerQuery = {}): Promise<AdminPointEntryPage> {
  const params = new URLSearchParams()
  if (query.userId)
    params.set('userId', query.userId)
  if (query.reviewId != null)
    params.set('reviewId', String(query.reviewId))
  params.set('limit', String(query.limit ?? 25))
  params.set('offset', String(query.offset ?? 0))
  return await request<AdminPointEntryPage>(`/api/v1/admin/points/ledger?${params.toString()}`)
}

export async function revokePointEntry(id: number, reason: string): Promise<AdminPointEntry> {
  return await request<AdminPointEntry>(`/api/v1/admin/points/ledger/${id}/revoke`, {
    method: 'POST',
    body: JSON.stringify({ reason }),
  })
}
