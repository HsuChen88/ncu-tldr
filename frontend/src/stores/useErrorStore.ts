import type { ErrorReportContext } from '@/api/errorReports'
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ApiError } from '@/api/client'

export interface ShowErrorOptions {
  title?: string
  message?: string
  context?: Partial<ErrorReportContext>
}

const DEFAULT_MESSAGE_LIMIT = 2000

function describe(error: unknown): { message: string, stack?: string } {
  if (error instanceof Error) {
    return { message: `${error.name}: ${error.message}`, stack: error.stack }
  }
  if (typeof error === 'string') {
    return { message: error }
  }
  try {
    return { message: JSON.stringify(error) ?? String(error) }
  }
  catch {
    return { message: String(error) }
  }
}

/**
 * Single source of truth for the global「傳送錯誤資訊」dialog.
 *
 * Everything that can fail funnels in here — uncaught component errors, unhandled
 * rejections, router failures, and 5xx/network API errors — so the app only ever shows
 * one error overlay, carrying the context the user's report needs.
 */
export const useErrorStore = defineStore('error', () => {
  const visible = ref(false)
  const title = ref<string | undefined>()
  const message = ref<string | undefined>()
  const context = ref<ErrorReportContext | null>(null)

  function currentRoute(): string | undefined {
    if (typeof window === 'undefined') {
      return undefined
    }
    return `${window.location.pathname}${window.location.search}`
  }

  /** Open the dialog with caller-supplied copy. A specific message always wins over a generic one. */
  function show(options: ShowErrorOptions = {}): void {
    title.value = options.title
    message.value = options.message
    context.value = {
      message: (options.context?.message ?? options.title ?? options.message ?? 'Unknown error')
        .slice(0, DEFAULT_MESSAGE_LIMIT),
      route: currentRoute(),
      ...options.context,
    }
    visible.value = true
  }

  /** Open the dialog for a thrown value, keeping its message and stack for the report. */
  function captureException(error: unknown, extra: Partial<ErrorReportContext> = {}): void {
    const { message: errorMessage, stack } = describe(error)

    // A burst of identical failures should not reset what the user is already typing.
    if (visible.value && context.value?.message === errorMessage) {
      return
    }

    title.value = undefined
    message.value = undefined
    context.value = {
      message: errorMessage.slice(0, DEFAULT_MESSAGE_LIMIT),
      stack,
      route: currentRoute(),
      errorId: error instanceof ApiError ? error.errorId : undefined,
      ...extra,
    }
    visible.value = true
  }

  function close(): void {
    visible.value = false
  }

  return { captureException, close, context, message, show, title, visible }
})
