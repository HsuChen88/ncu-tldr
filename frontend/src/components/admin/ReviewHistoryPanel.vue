<script setup lang="ts">
import type { ReviewHistory } from '@/api/adminModeration'
import { useFocusTrap } from '@vueuse/integrations/useFocusTrap'
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { getReviewHistory } from '@/api/adminModeration'
import { ApiError } from '@/api/client'
import { reasonLabel, statusLabel } from '@/utils/moderationLabels'

const props = defineProps<{
  reviewId: number
}>()

const emit = defineEmits<{
  close: []
}>()

const JOB_STATUS_LABELS: Record<string, string> = {
  pending: '排隊中',
  running: '執行中',
  succeeded: '成功',
  failed: '失敗',
  superseded: '已被新版取代',
}

const history = ref<ReviewHistory | null>(null)
const isLoading = ref(false)
const errorMessage = ref('')

function formatTime(value: string | null): string {
  return value ? new Date(value).toLocaleString('zh-TW', { hour12: false }) : '—'
}

function formatDuration(ms: number | null): string {
  if (ms === null)
    return '—'
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} 秒` : `${ms} 毫秒`
}

async function load(): Promise<void> {
  isLoading.value = true
  errorMessage.value = ''
  history.value = null
  try {
    history.value = await getReviewHistory(props.reviewId)
  }
  catch (error) {
    errorMessage.value = error instanceof ApiError && error.status === 404 ? '找不到這則評論。' : '無法載入詳細紀錄。'
  }
  finally {
    isLoading.value = false
  }
}

const dialogRef = ref<HTMLElement | null>(null)
const { activate, deactivate } = useFocusTrap(dialogRef, { fallbackFocus: () => dialogRef.value as HTMLElement })

// Remember the opener so focus can return to it, and lock background scroll (same as NavBar).
const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
let previousOverflow = ''

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape')
    emit('close')
}

function handleBackdropClick(event: MouseEvent): void {
  if (event.target === event.currentTarget)
    emit('close')
}

watch(() => props.reviewId, load)
onMounted(() => {
  previousOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  document.addEventListener('keydown', handleKeydown)
  activate()
  load()
})
onUnmounted(() => {
  document.removeEventListener('keydown', handleKeydown)
  deactivate()
  document.body.style.overflow = previousOverflow
  opener?.focus()
})
</script>

<template>
  <Teleport to="body">
    <div class="history__backdrop" data-test="backdrop" @click="handleBackdropClick">
      <aside ref="dialogRef" class="history" role="dialog" aria-modal="true" aria-labelledby="history-title" tabindex="-1">
        <header class="history__header">
          <h3 id="history-title" class="history__title">
            詳細紀錄 #{{ reviewId }}
          </h3>
          <button type="button" class="history__close" @click="emit('close')">
            關閉
          </button>
        </header>

        <p v-if="isLoading" class="history__state">
          載入中...
        </p>
        <p v-else-if="errorMessage" class="history__state" role="alert">
          {{ errorMessage }}
        </p>

        <template v-else-if="history">
          <p class="history__summary">
            {{ history.review.courseTitle }}．{{ history.review.semester }}．目前狀態 {{ statusLabel(history.review.status) }}（版本 {{ history.review.version }}）
          </p>

          <h4 class="history__heading">
            AI 審核紀錄
          </h4>
          <p v-if="history.jobs.length === 0" class="history__state">
            沒有審核紀錄。
          </p>
          <ol v-else class="history__list" aria-label="審核工作時間軸">
            <li v-for="job in history.jobs" :key="job.id" class="history__item" data-test="job">
              <p class="history__line">
                <strong>#{{ job.id }}</strong>
                <span>版本 {{ job.reviewVersion }}</span>
                <span class="history__tag">{{ JOB_STATUS_LABELS[job.status] ?? job.status }}</span>
                <span v-if="job.outcome" class="history__tag">結果：{{ statusLabel(job.outcome) }}</span>
              </p>
              <p class="history__meta">
                建立 {{ formatTime(job.createdAt) }}；完成 {{ formatTime(job.finishedAt) }}；嘗試 {{ job.attempts }} 次；耗時 {{ formatDuration(job.durationMs) }}
              </p>
              <p v-if="job.reasons?.length" class="history__chips">
                <span v-for="reason in job.reasons" :key="reason" class="history__chip">{{ reasonLabel(reason) }}</span>
              </p>
              <p class="history__meta">
                模型 {{ job.modelVersion ?? '—' }}／規則 {{ job.ruleVersion ?? '—' }}／題組 {{ job.questionSetVersion ?? '—' }}
              </p>
              <p class="history__meta">
                Token {{ job.promptTokens ?? '—' }} + {{ job.completionTokens ?? '—' }}；成本 {{ job.estimatedCostUsd === null ? '—' : `US$${job.estimatedCostUsd.toFixed(4)}` }}
              </p>
              <p v-if="job.errorCode" class="history__meta history__meta--error">
                錯誤代碼：<code>{{ job.errorCode }}</code>
              </p>
            </li>
          </ol>

          <h4 class="history__heading">
            人工操作
          </h4>
          <p v-if="history.actions.length === 0" class="history__state">
            沒有人工操作。
          </p>
          <ul v-else class="history__list" aria-label="人工操作紀錄">
            <li v-for="action in history.actions" :key="action.id" class="history__item" data-test="action">
              <p class="history__line">
                <strong>{{ action.actorDisplayName ?? '系統' }}</strong>
                <span>{{ statusLabel(action.fromStatus) }} → {{ statusLabel(action.toStatus) }}</span>
                <span>（版本 {{ action.reviewVersion }}）</span>
              </p>
              <p class="history__meta">
                {{ formatTime(action.createdAt) }}
              </p>
              <p v-if="action.note" class="history__note">
                {{ action.note }}
              </p>
            </li>
          </ul>

          <h4 class="history__heading">
            扣分建議
          </h4>
          <p v-if="history.creditSuggestions.length === 0" class="history__state">
            沒有扣分建議。
          </p>
          <ul v-else class="history__list" aria-label="扣分建議紀錄">
            <li v-for="suggestion in history.creditSuggestions" :key="suggestion.id" class="history__item" data-test="suggestion">
              <p class="history__line">
                <strong>#{{ suggestion.id }}</strong>
                <span class="history__tag">{{ { suggested: '待確認', confirmed: '已確認', rejected: '已駁回', revoked: '已撤銷' }[suggestion.status] }}</span>
                <span>版本 {{ suggestion.reviewVersion }}</span>
              </p>
              <p class="history__chips">
                <span v-for="code in suggestion.reasonCodes" :key="code" class="history__chip">{{ reasonLabel(code) }}</span>
              </p>
              <p class="history__meta">
                建立 {{ formatTime(suggestion.createdAt) }}
              </p>
              <p v-if="suggestion.decisionNote" class="history__note">
                備註：{{ suggestion.decisionNote }}
              </p>
              <p v-if="suggestion.revokeReason" class="history__note">
                撤銷原因：{{ suggestion.revokeReason }}
              </p>
            </li>
          </ul>
        </template>
      </aside>
    </div>
  </Teleport>
</template>

<style scoped>
.history__backdrop {
  position: fixed;
  inset: 0;
  z-index: 9000;
  display: flex;
  justify-content: flex-end;
  background: rgba(0, 0, 0, 0.35);
}

.history {
  height: 100%;
  width: min(480px, 100vw);
  padding: var(--spacing-md);
  overflow-y: auto;
  background: var(--color-surface);
  box-shadow: var(--shadow-xl);
  outline: none;
}

.history__header {
  position: sticky;
  top: calc(-1 * var(--spacing-md));
  z-index: 1;
  margin: calc(-1 * var(--spacing-md)) calc(-1 * var(--spacing-md)) 0;
  padding: var(--spacing-md);
  background: var(--color-surface);
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
  justify-content: space-between;
}

.history__title {
  font-size: var(--font-size-lg);
  font-weight: 800;
  color: var(--color-text-primary);
}

.history__close {
  height: 36px;
  padding: 0 14px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
}

.history__summary,
.history__meta,
.history__state,
.history__note {
  margin: 4px 0 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  overflow-wrap: anywhere;
}

.history__meta--error {
  color: var(--color-error);
}

.history__heading {
  margin: var(--spacing-lg) 0 var(--spacing-xs);
  font-size: var(--font-size-md);
  font-weight: 700;
  color: var(--color-text-primary);
}

.history__list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-sm);
  margin: 0;
  padding: 0;
  list-style: none;
}

.history__item {
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
}

.history__line {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: center;
  margin: 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
}

.history__tag,
.history__chip {
  padding: 2px 8px;
  border-radius: var(--radius-full);
  background: var(--color-tag-bg);
  color: var(--color-tag-text);
  font-size: var(--font-size-xs);
}

.history__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 6px 0 0;
}
</style>
