import { request } from './client'

export type ErrorReportSource = 'user' | 'server'
export type ErrorReportStatus = 'new' | 'investigating' | 'resolved' | 'ignored'

export interface ErrorReport {
  id: string
  errorId: string
  source: ErrorReportSource
  status: ErrorReportStatus
  userId: string | null
  message: string
  stack: string | null
  userDescription: string | null
  route: string | null
  apiPath: string | null
  httpStatus: number | null
  userAgent: string | null
  appVersion: string | null
  adminNote: string | null
  createdAt: string
  resolvedAt: string | null
}

export interface ErrorReportPage {
  items: ErrorReport[]
  total: number
}

export interface ListErrorReportsQuery {
  status?: ErrorReportStatus
  source?: ErrorReportSource
  limit?: number
  offset?: number
}

export interface UpdateErrorReportPayload {
  status?: ErrorReportStatus
  adminNote?: string
}

export async function listErrorReports(query: ListErrorReportsQuery = {}): Promise<ErrorReportPage> {
  const params = new URLSearchParams()
  if (query.status)
    params.set('status', query.status)
  if (query.source)
    params.set('source', query.source)
  params.set('limit', String(query.limit ?? 50))
  params.set('offset', String(query.offset ?? 0))

  return await request<ErrorReportPage>(`/api/v1/admin/error-reports?${params.toString()}`)
}

export async function getErrorReportStats(): Promise<Record<string, number>> {
  return await request<Record<string, number>>('/api/v1/admin/error-reports/stats')
}

export async function updateErrorReport(
  id: string,
  payload: UpdateErrorReportPayload,
): Promise<ErrorReport> {
  return await request<ErrorReport>(`/api/v1/admin/error-reports/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}
