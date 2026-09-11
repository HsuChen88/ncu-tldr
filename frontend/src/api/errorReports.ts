import { request } from './client'

/** Everything the「傳送錯誤資訊」dialog knows about the failure it is showing. */
export interface ErrorReportContext {
  /** Human-readable error message — required by the backend. */
  message: string
  /** Correlation id handed back by a backend 500, when there was one. */
  errorId?: string
  stack?: string
  /** SPA route the user was on. */
  route?: string
  /** `METHOD /path` of the failing request, when the failure came from the API. */
  apiPath?: string
  httpStatus?: number
}

export interface ErrorReportPayload extends ErrorReportContext {
  userDescription?: string
  appVersion?: string
}

export interface ErrorReportCreated {
  id: string
  errorId: string
}

export async function submitErrorReport(payload: ErrorReportPayload): Promise<ErrorReportCreated> {
  return await request<ErrorReportCreated>('/api/v1/error-reports', {
    method: 'POST',
    body: JSON.stringify(payload),
    // A failing report endpoint must not re-open the dialog that is submitting it.
    skipGlobalErrorToast: true,
  })
}
