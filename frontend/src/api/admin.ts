import { request } from './client'

export type MaintenanceMode = 'off' | 'manual' | 'scheduled'

export interface MaintenanceStatus {
  mode: MaintenanceMode
  active: boolean
  startsAt: string | null
  endsAt: string | null
}

export interface MaintenanceSettings extends MaintenanceStatus {
  updatedAt: string | null
  updatedBy: string | null
}

export interface MaintenanceUpdate {
  mode: MaintenanceMode
  startsAt: string | null
  endsAt: string | null
}

export async function getMaintenanceStatus(): Promise<MaintenanceStatus> {
  return await request<MaintenanceStatus>('/api/v1/maintenance')
}

export async function getMaintenanceSettings(): Promise<MaintenanceSettings> {
  return await request<MaintenanceSettings>('/api/v1/admin/maintenance')
}

export async function updateMaintenanceSettings(payload: MaintenanceUpdate): Promise<MaintenanceSettings> {
  return await request<MaintenanceSettings>('/api/v1/admin/maintenance', {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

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

export type CourseSyncStatus = 'running' | 'succeeded' | 'unchanged' | 'failed' | 'rejected'
export type CourseSyncStage = 'fetch' | 'import'
export type CourseSyncTrigger = 'scheduled' | 'manual'

export interface CourseSyncRun {
  id: number
  status: CourseSyncStatus
  stage: CourseSyncStage
  trigger: CourseSyncTrigger
  semester: string | null
  sourceVersion: string | null
  sourceUpdatedAt: string | null
  snapshotId: number | null
  affected: Record<string, number>
  errorMessage: string | null
  startedAt: string
  finishedAt: string | null
  notifiedAt: string | null
}

export interface CourseSyncHealth {
  lastSuccessAt: string | null
  inSeason: boolean
  overdue: boolean
  overdueAfterHours: number
  seasonMonths: number[]
}

export interface CourseSyncRunPage {
  items: CourseSyncRun[]
  total: number
  health: CourseSyncHealth
}

export async function listCourseSyncRuns(query: { limit?: number, offset?: number } = {}): Promise<CourseSyncRunPage> {
  const params = new URLSearchParams({
    limit: String(query.limit ?? 20),
    offset: String(query.offset ?? 0),
  })
  return await request<CourseSyncRunPage>(`/api/v1/admin/course-sync/runs?${params.toString()}`)
}
