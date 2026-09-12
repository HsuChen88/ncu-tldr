const NON_REFRESHABLE_401_PATHS = new Set([
  '/api/v1/auth/login',
  '/api/v1/auth/register',
  '/api/v1/auth/refresh',
])
const AUTH_PROBE_PATH = '/api/v1/auth/me'

/** `status` used when `fetch` itself failed and no HTTP response ever arrived. */
export const NETWORK_ERROR_STATUS = 0

export interface RequestOptions extends RequestInit {
  /**
   * Do not let the global error toast open for this request.
   * Only the error-report endpoint sets this — otherwise a failing report
   * would re-open the dialog that is trying to submit it.
   */
  skipGlobalErrorToast?: boolean
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    /** Correlation id from a backend 500, forwarded with any user error report. */
    public readonly errorId?: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

export function getDataSourceLabel(): 'API' {
  return 'API'
}

function shouldAttemptRefresh(path: string, isRetry: boolean, status: number): boolean {
  if (status !== 401 || isRetry) {
    return false
  }
  return !NON_REFRESHABLE_401_PATHS.has(path)
}

async function doFetch(path: string, options: RequestInit): Promise<Response> {
  return fetch(path, {
    ...options,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers as Record<string, string> | undefined),
    },
  })
}

interface ErrorBody {
  /** FastAPI 422 回傳的是 `[{ loc, msg, type }]`，其餘錯誤才是字串。 */
  detail?: unknown
  errorId?: string
  code?: string
}

async function readErrorBody(response: Response): Promise<ErrorBody> {
  try {
    return await response.json() as ErrorBody
  }
  catch {
    // ignore json parse errors
    return {}
  }
}

/**
 * 把後端的 `detail` 轉成可讀訊息。直接丟給 `Error` 會把驗證錯誤陣列
 * 變成 `[object Object]`，錯誤回報就失去了追查價值。
 */
function describeDetail(detail: unknown, fallback: string): string {
  if (typeof detail === 'string')
    return detail || fallback
  if (detail === null || detail === undefined)
    return fallback

  const items = Array.isArray(detail) ? detail : [detail]
  const messages = items.flatMap((item) => {
    if (typeof item === 'string')
      return [item]
    if (typeof item !== 'object' || item === null)
      return []
    const { loc, msg } = item as { loc?: unknown, msg?: unknown }
    if (typeof msg !== 'string')
      return []
    return [Array.isArray(loc) ? `${loc.join('.')}: ${msg}` : msg]
  })

  return messages.length > 0 ? messages.join('; ') : fallback
}

/**
 * Surface a failure the caller may not handle. 5xx and network failures are never
 * actionable by the user, so they always open the global「傳送錯誤資訊」dialog.
 */
async function openGlobalErrorToast(error: ApiError, method: string, path: string): Promise<void> {
  const { useErrorStore } = await import('@/stores/useErrorStore')
  useErrorStore().captureException(error, {
    apiPath: `${method} ${path}`,
    httpStatus: error.status,
    errorId: error.errorId,
  })
}

function isGlobalToastWorthy(status: number): boolean {
  return status >= 500 || status === NETWORK_ERROR_STATUS
}

export async function request<T>(path: string, options: RequestOptions = {}, _isRetry = false): Promise<T> {
  const { skipGlobalErrorToast = false, ...fetchOptions } = options
  const method = (fetchOptions.method ?? 'GET').toUpperCase()

  let response: Response
  try {
    response = await doFetch(path, fetchOptions)
  }
  catch (cause) {
    const error = new ApiError(
      cause instanceof Error ? cause.message : '無法連線到伺服器',
      NETWORK_ERROR_STATUS,
    )
    if (!skipGlobalErrorToast) {
      await openGlobalErrorToast(error, method, path)
    }
    throw error
  }

  if (shouldAttemptRefresh(path, _isRetry, response.status)) {
    const refreshResponse = await doFetch('/api/v1/auth/refresh', { method: 'POST' })
    if (!refreshResponse.ok) {
      if (path === AUTH_PROBE_PATH)
        throw new ApiError('Not authenticated', 401)
      const { useAuthStore } = await import('@/stores/useAuthStore')
      useAuthStore().logout().catch(() => {
        // ignore logout errors in error handler
      })
      const { default: router } = await import('@/router')
      router.push({ name: 'login' })
      throw new ApiError('Session expired', 401)
    }
    return request<T>(path, options, true)
  }

  if (!response.ok) {
    if (response.status === 401) {
      if (NON_REFRESHABLE_401_PATHS.has(path) || path === AUTH_PROBE_PATH) {
        const body = await readErrorBody(response)
        throw new ApiError(describeDetail(body.detail, 'Unauthorized'), 401, body.errorId)
      }
      const { useAuthStore } = await import('@/stores/useAuthStore')
      useAuthStore().logout().catch(() => {
        // ignore logout errors in error handler
      })
      const { default: router } = await import('@/router')
      router.push({ name: 'login' })
      throw new ApiError('Session expired', 401)
    }

    const body = await readErrorBody(response)
    if (response.status === 503 && body.code === 'SYSTEM_MAINTENANCE') {
      const { default: router } = await import('@/router')
      if (router.currentRoute.value.name !== 'maintenance')
        await router.push({ name: 'maintenance' })
      throw new ApiError('系統維護中，請稍後再試。', 503)
    }
    const error = new ApiError(
      describeDetail(body.detail, `Request failed with status ${response.status}`),
      response.status,
      body.errorId,
    )
    if (!skipGlobalErrorToast && isGlobalToastWorthy(response.status)) {
      await openGlobalErrorToast(error, method, path)
    }
    throw error
  }

  if (response.status === 204) {
    return undefined as T
  }
  return await response.json() as T
}
