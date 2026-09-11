import type { App } from 'vue'
import type { Router } from 'vue-router'
import { useErrorStore } from '@/stores/useErrorStore'

/**
 * Route every uncaught failure to the global「傳送錯誤資訊」dialog.
 *
 * Covers the four ways an exception escapes in a Vue SPA: component render/lifecycle
 * errors, synchronous window errors, unhandled promise rejections, and router
 * navigation/chunk-loading failures. API errors are captured in `api/client.ts`.
 *
 * Must be called after Pinia is installed — it resolves the error store immediately.
 */
export function registerGlobalErrorHandlers(app: App, router: Router): void {
  const errorStore = useErrorStore()

  app.config.errorHandler = (error, _instance, info) => {
    console.error('[vue] uncaught error', error, info)
    errorStore.captureException(error)
  }

  window.addEventListener('error', (event) => {
    // Resource-load failures (a broken <img>) fire here too but are not ErrorEvents.
    if (!(event instanceof ErrorEvent)) {
      return
    }
    errorStore.captureException(event.error ?? event.message)
  })

  window.addEventListener('unhandledrejection', (event) => {
    errorStore.captureException(event.reason)
  })

  router.onError((error) => {
    console.error('[router] navigation failed', error)
    errorStore.captureException(error)
  })
}
