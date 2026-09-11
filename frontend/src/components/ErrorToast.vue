<script setup lang="ts">
import type { ErrorReportContext } from '@/api/errorReports'
import { useFocusTrap } from '@vueuse/integrations/useFocusTrap'
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { submitErrorReport } from '@/api/errorReports'
import sorryDolphin from '@/assets/sorry_dophin.png'

const props = defineProps<{
  visible: boolean
  title?: string
  message?: string
  /** Technical details sent with the report. Omit it and only the visible copy is sent. */
  context?: ErrorReportContext | null
}>()

const emit = defineEmits<{
  close: []
}>()

const DESCRIPTION_MAX_LENGTH = 1000
const CLOSE_AFTER_SENT_MS = 1600

type ReportState = 'idle' | 'sending' | 'sent' | 'failed'

const dialogRef = ref<HTMLElement | null>(null)
const { activate, deactivate } = useFocusTrap(dialogRef, { allowOutsideClick: true })

const description = ref('')
const reportState = ref<ReportState>('idle')
let closeTimer: ReturnType<typeof setTimeout> | null = null

const reportButtonLabel = computed(() => {
  switch (reportState.value) {
    case 'sending':
      return '傳送中...'
    case 'sent':
      return '已送出，謝謝你！'
    case 'failed':
      return '傳送失敗，再試一次'
    default:
      return '傳送錯誤資訊'
  }
})

function clearCloseTimer() {
  if (closeTimer) {
    clearTimeout(closeTimer)
    closeTimer = null
  }
}

function closeToast() {
  clearCloseTimer()
  emit('close')
}

function safeActivateFocusTrap() {
  try {
    activate()
  }
  catch {
    // Ignore trap activation failures and keep the toast usable.
  }
}

function safeDeactivateFocusTrap() {
  try {
    deactivate()
  }
  catch {
    // Ignore trap deactivation failures and keep close flow stable.
  }
}

watch(
  () => props.visible,
  async (visible) => {
    if (visible) {
      // Each new error starts a fresh report.
      description.value = ''
      reportState.value = 'idle'
      clearCloseTimer()
      await nextTick()
      safeActivateFocusTrap()
      return
    }

    safeDeactivateFocusTrap()
  },
  { flush: 'post' },
)

onUnmounted(() => {
  clearCloseTimer()
  safeDeactivateFocusTrap()
})

async function handleReport() {
  if (reportState.value === 'sending' || reportState.value === 'sent') {
    return
  }

  reportState.value = 'sending'
  const trimmedDescription = description.value.trim()

  try {
    await submitErrorReport({
      message: props.context?.message ?? props.title ?? props.message ?? '使用者回報的問題',
      errorId: props.context?.errorId,
      stack: props.context?.stack,
      route: props.context?.route,
      apiPath: props.context?.apiPath,
      httpStatus: props.context?.httpStatus,
      userDescription: trimmedDescription === '' ? undefined : trimmedDescription,
    })
    reportState.value = 'sent'
    closeTimer = setTimeout(closeToast, CLOSE_AFTER_SENT_MS)
  }
  catch {
    // The reporting channel itself is down; let the user retry rather than swallow it.
    reportState.value = 'failed'
  }
}
</script>

<template>
  <Teleport to="body">
    <Transition name="error-fade">
      <div v-if="visible" class="error-overlay" @click.self="closeToast">
        <div ref="dialogRef" class="error-toast" role="alert" aria-label="錯誤訊息">
          <button
            class="error-toast__close"
            type="button"
            aria-label="關閉"
            @click="closeToast"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
              <path d="M18 6L6 18M6 6l12 12" />
            </svg>
          </button>

          <div class="error-toast__content">
            <div class="error-toast__image-wrapper">
              <img
                :src="sorryDolphin"
                alt="抱歉的海豚"
                class="error-toast__image"
              >
            </div>
            <div class="error-toast__text">
              <h3 class="error-toast__title">
                {{ title ?? '哎呀，出了點小狀況' }}
              </h3>
              <p class="error-toast__message">
                {{ message ?? '不好意思讓你遇到這個問題了！我們已經知道囉，管理員會盡快來處理，請稍後再試試看吧～' }}
              </p>
            </div>
          </div>

          <div class="error-toast__report">
            <label class="error-toast__label" for="error-toast-description">
              可以描述一下發生什麼事嗎？（選填）
            </label>
            <textarea
              id="error-toast-description"
              v-model="description"
              class="error-toast__textarea"
              :maxlength="DESCRIPTION_MAX_LENGTH"
              :disabled="reportState === 'sending' || reportState === 'sent'"
              rows="3"
              placeholder="例如：我按下送出評價之後就跳出這個畫面"
            />
            <p v-if="reportState === 'sent'" class="error-toast__hint error-toast__hint--ok">
              已收到你的回報，管理員會盡快看到，謝謝你！
            </p>
            <p v-else-if="reportState === 'failed'" class="error-toast__hint error-toast__hint--bad">
              回報沒有送出去，請確認網路後再試一次。
            </p>
          </div>

          <button
            class="error-toast__report-btn"
            type="button"
            :disabled="reportState === 'sending' || reportState === 'sent'"
            @click="handleReport"
          >
            {{ reportButtonLabel }}
          </button>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.error-overlay {
  position: fixed;
  inset: 0;
  z-index: 9999;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.25);
  backdrop-filter: blur(2px);
  -webkit-backdrop-filter: blur(2px);
  padding: var(--spacing-md);
}

.error-toast {
  position: relative;
  width: 100%;
  max-width: 480px;
  border-radius: var(--radius-xl);
  background: var(--color-surface);
  box-shadow: var(--shadow-xl);
  padding: var(--spacing-lg) var(--spacing-xl);
}

.error-toast__close {
  position: absolute;
  top: var(--spacing-md);
  right: var(--spacing-md);
  width: 28px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius-sm);
  color: var(--color-text-muted);
  transition: all var(--transition-fast);
}

.error-toast__close:hover {
  color: var(--color-text-primary);
  background: var(--color-background-alt);
}

.error-toast__close svg {
  width: 18px;
  height: 18px;
}

.error-toast__content {
  display: flex;
  align-items: flex-start;
  gap: var(--spacing-md);
  margin-bottom: var(--spacing-md);
}

.error-toast__image-wrapper {
  flex-shrink: 0;
  width: 160px;
  height: 160px;
}

.error-toast__image {
  width: 100%;
  height: 100%;
  object-fit: cover;
  mask-image: radial-gradient(circle, black 50%, transparent 100%);
  -webkit-mask-image: radial-gradient(circle, black 50%, transparent 100%);
}

.error-toast__text {
  flex: 1;
  min-width: 0;
  padding-right: var(--spacing-lg);
}

.error-toast__title {
  font-size: var(--font-size-lg);
  font-weight: 800;
  color: var(--color-text-primary);
  margin-bottom: var(--spacing-md);
}

.error-toast__message {
  font-size: var(--font-size-md);
  color: var(--color-text-secondary);
  line-height: 1.8;
  margin: 0;
}

.error-toast__report {
  margin-bottom: var(--spacing-md);
}

.error-toast__label {
  display: block;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  margin-bottom: var(--spacing-xs);
}

.error-toast__textarea {
  width: 100%;
  padding: var(--spacing-sm);
  border: 1px solid var(--color-background-alt);
  border-radius: var(--radius-md);
  background: var(--color-background-alt);
  color: var(--color-text-primary);
  font-family: inherit;
  font-size: var(--font-size-sm);
  line-height: 1.6;
  resize: vertical;
  transition: border-color var(--transition-fast);
}

.error-toast__textarea:focus {
  outline: none;
  border-color: var(--color-accent-primary);
}

.error-toast__textarea:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.error-toast__hint {
  margin: var(--spacing-xs) 0 0;
  font-size: var(--font-size-sm);
}

.error-toast__hint--ok {
  color: var(--color-accent-primary);
}

.error-toast__hint--bad {
  color: var(--color-text-muted);
}

.error-toast__report-btn {
  width: 100%;
  padding: 12px;
  border-radius: var(--radius-full);
  background: var(--color-accent-primary);
  color: white;
  font-size: var(--font-size-sm);
  font-weight: 600;
  transition: all var(--transition-fast);
}

.error-toast__report-btn:hover:not(:disabled) {
  background: var(--color-text-primary);
  transform: translateY(-1px);
  box-shadow: var(--shadow-md);
}

.error-toast__report-btn:disabled {
  opacity: 0.7;
  cursor: default;
}

.error-fade-enter-active,
.error-fade-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}

.error-fade-enter-from,
.error-fade-leave-to {
  opacity: 0;
  transform: translateY(8px) scale(0.98);
}

/* Tablet */
@media (max-width: 768px) {
  .error-toast {
    max-width: 400px;
  }

  .error-toast__image-wrapper {
    width: 120px;
    height: 120px;
  }
}

/* Mobile */
@media (max-width: 480px) {
  .error-toast {
    max-width: 100%;
    padding: var(--spacing-md) var(--spacing-lg);
  }

  .error-toast__content {
    flex-direction: column;
    align-items: center;
    text-align: center;
  }

  .error-toast__image-wrapper {
    width: 100px;
    height: 100px;
  }

  .error-toast__text {
    padding-right: 0;
  }

  .error-toast__title {
    font-size: var(--font-size-md);
  }

  .error-toast__message {
    font-size: var(--font-size-sm);
  }
}
</style>
