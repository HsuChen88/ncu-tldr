<script setup lang="ts">
import type { ManualDecisionStatus, ReviewModerationItem, ReviewStatus } from '@/api/adminModeration'
import { computed, onMounted, ref, watch } from 'vue'
import { decideReviewModeration, listReviewModeration } from '@/api/adminModeration'
import { ApiError } from '@/api/client'
import { answerLabel, questionLabel, reasonLabel, statusLabel } from '@/utils/moderationLabels'
import ReviewHistoryPanel from './ReviewHistoryPanel.vue'

const props = defineProps<{
  status: ReviewStatus
}>()

const emit = defineEmits<{
  'update:status': [status: ReviewStatus]
}>()

const PAGE_SIZE = 25
const STATUS_OPTIONS: ReviewStatus[] = ['needs_review', 'collapsed', 'pending', 'accepted', 'not_required']
const DECIDABLE: ReviewStatus[] = ['needs_review', 'collapsed', 'accepted']
const DECISION_LABELS: Record<ManualDecisionStatus, string> = { accepted: '通過', collapsed: '收合' }
const JUDGMENT_ORDER = [
  'comprehensible_substantive',
  'course_related_info',
  'emotion_only',
  'irrelevant_or_ad',
  'contradicts_same_semester',
]

const items = ref<ReviewModerationItem[]>([])
const total = ref(0)
const page = ref(0)
const isLoading = ref(false)
const loadFailed = ref(false)
const courseIdInput = ref('')
const notice = ref<{ kind: 'success' | 'error', text: string } | null>(null)
const confirming = ref<{ reviewId: number, status: ManualDecisionStatus } | null>(null)
const noteDraft = ref('')
const isSaving = ref(false)
const historyId = ref<number | null>(null)

// Safari does not focus buttons on click; focus explicitly so the drawer can return focus here.
function openHistory(reviewId: number, event: MouseEvent): void {
  (event.currentTarget as HTMLElement | null)?.focus()
  historyId.value = reviewId
}

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))
const courseId = computed(() => {
  const value = Number.parseInt(courseIdInput.value, 10)
  return Number.isNaN(value) || value <= 0 ? undefined : value
})

function formatTime(value: string): string {
  return new Date(value).toLocaleString('zh-TW', { hour12: false })
}

function judgmentRows(item: ReviewModerationItem) {
  const judgments = item.latestJob?.judgments
  if (!judgments)
    return []
  const keys = [...JUDGMENT_ORDER.filter(key => key in judgments), ...Object.keys(judgments).filter(key => !JUDGMENT_ORDER.includes(key))]
  return keys.map((key) => {
    const judgment = judgments[key]!
    return { key, label: questionLabel(key), answer: answerLabel(judgment.answer), percent: Math.round(judgment.confidence * 100), reason: judgment.reason }
  })
}

async function load(): Promise<void> {
  isLoading.value = true
  loadFailed.value = false
  try {
    const result = await listReviewModeration({
      status: props.status,
      courseId: courseId.value,
      limit: PAGE_SIZE,
      offset: page.value * PAGE_SIZE,
    })
    items.value = result.items
    total.value = result.total
  }
  catch {
    loadFailed.value = true
    items.value = []
    total.value = 0
  }
  finally {
    isLoading.value = false
  }
}

function startDecision(item: ReviewModerationItem, status: ManualDecisionStatus): void {
  confirming.value = { reviewId: item.reviewId, status }
  noteDraft.value = ''
}

function cancelDecision(): void {
  confirming.value = null
  noteDraft.value = ''
}

async function submitDecision(item: ReviewModerationItem): Promise<void> {
  const pending = confirming.value
  if (!pending || isSaving.value)
    return

  isSaving.value = true
  notice.value = null
  try {
    const updated = await decideReviewModeration(item.reviewId, {
      status: pending.status,
      reviewVersion: item.version,
      note: noteDraft.value.trim() || null,
    })
    const revoked = updated.revokedSuggestionIds.length
    const rejected = updated.rejectedSuggestionIds.length
    let text = `評論 #${item.reviewId} 已${DECISION_LABELS[pending.status]}。`
    if (pending.status === 'accepted')
      text += `撤銷 ${revoked} 筆、駁回 ${rejected} 筆扣分建議。`
    notice.value = { kind: 'success', text }
    cancelDecision()
    await load()
  }
  catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      notice.value = { kind: 'error', text: '評論已更新，請重新整理' }
      cancelDecision()
      await load()
    }
    else {
      notice.value = { kind: 'error', text: '操作失敗，請稍後再試。' }
    }
  }
  finally {
    isSaving.value = false
  }
}

function goToPage(next: number): void {
  page.value = Math.min(Math.max(0, next), pageCount.value - 1)
}

watch([() => props.status, courseId], () => {
  page.value = 0
  cancelDecision()
  load()
})

watch(page, load)
onMounted(load)
</script>

<template>
  <section class="reviews" aria-label="評論審查">
    <div class="reviews__toolbar">
      <label class="reviews__field">
        狀態
        <select :value="status" aria-label="狀態篩選" @change="emit('update:status', ($event.target as HTMLSelectElement).value as ReviewStatus)">
          <option v-for="option in STATUS_OPTIONS" :key="option" :value="option">
            {{ statusLabel(option) }}
          </option>
        </select>
      </label>
      <label class="reviews__field">
        課程 ID
        <input v-model="courseIdInput" type="number" min="1" inputmode="numeric" aria-label="課程 ID 篩選" placeholder="全部">
      </label>
      <button type="button" class="reviews__button" :disabled="isLoading" @click="load">
        {{ isLoading ? '載入中...' : '重新整理' }}
      </button>
      <span class="reviews__total">共 {{ total }} 則</span>
    </div>

    <p v-if="notice" class="reviews__notice" :class="`reviews__notice--${notice.kind}`" :role="notice.kind === 'error' ? 'alert' : 'status'">
      {{ notice.kind === 'error' ? '錯誤：' : '完成：' }}{{ notice.text }}
    </p>

    <p v-if="isLoading && items.length === 0" class="reviews__state">
      載入中...
    </p>
    <p v-else-if="loadFailed" class="reviews__state">
      無法載入評論列表。
    </p>
    <p v-else-if="items.length === 0" class="reviews__state">
      目前沒有符合條件的評論。
    </p>

    <ul class="reviews__list">
      <li v-for="item in items" :key="item.reviewId" class="review" data-test="review">
        <header class="review__header">
          <strong class="review__course">{{ item.courseTitle }}</strong>
          <span class="review__meta">{{ item.semester }}</span>
          <span class="review__meta">{{ item.userDisplayName ?? '匿名' }}</span>
          <span class="review__meta">版本 {{ item.version }}</span>
          <span class="review__badge" :class="`review__badge--${item.status}`">{{ statusLabel(item.status) }}</span>
        </header>

        <p class="review__content">
          {{ item.content ?? '（無內容）' }}
        </p>

        <p v-if="item.reasons?.length" class="review__chips" aria-label="審核原因">
          <span v-for="reason in item.reasons" :key="reason" class="review__chip">{{ reasonLabel(reason) }}</span>
        </p>

        <ul v-if="judgmentRows(item).length" class="review__judgments" aria-label="Jev 判斷">
          <li v-for="row in judgmentRows(item)" :key="row.key" class="judgment" :title="row.reason">
            <span class="judgment__label">{{ row.label }}</span>
            <span class="judgment__answer">{{ row.answer }}</span>
            <span class="judgment__bar" role="img" :aria-label="`信心 ${row.percent}%`">
              <span class="judgment__fill" :style="{ width: `${row.percent}%` }" />
            </span>
            <span class="judgment__percent">{{ row.percent }}%</span>
          </li>
        </ul>

        <p class="review__meta">
          更新 {{ formatTime(item.updatedAt) }}
        </p>

        <div class="review__actions">
          <template v-if="DECIDABLE.includes(item.status)">
            <button
              v-for="decision in (['accepted', 'collapsed'] as ManualDecisionStatus[])"
              :key="decision"
              type="button"
              :disabled="item.status === decision || isSaving"
              :data-action="decision"
              @click="startDecision(item, decision)"
            >
              {{ DECISION_LABELS[decision] }}
            </button>
          </template>
          <button type="button" data-action="history" @click="openHistory(item.reviewId, $event)">
            詳細紀錄
          </button>
        </div>

        <form
          v-if="confirming?.reviewId === item.reviewId"
          class="review__confirm"
          @submit.prevent="submitDecision(item)"
        >
          <p class="review__confirm-text">
            確定要將這則評論（版本 {{ item.version }}）標為「{{ DECISION_LABELS[confirming.status] }}」嗎？
          </p>
          <label class="review__field">
            備註（選填）
            <textarea v-model="noteDraft" rows="2" maxlength="2000" />
          </label>
          <div class="review__actions">
            <button type="submit" data-action="confirm" :disabled="isSaving">
              {{ isSaving ? '送出中...' : `確認${DECISION_LABELS[confirming.status]}` }}
            </button>
            <button type="button" data-action="cancel" :disabled="isSaving" @click="cancelDecision">
              取消
            </button>
          </div>
        </form>
      </li>
    </ul>

    <nav v-if="pageCount > 1" class="reviews__pager" aria-label="分頁">
      <button type="button" :disabled="page === 0" @click="goToPage(page - 1)">
        上一頁
      </button>
      <span>{{ page + 1 }} / {{ pageCount }}</span>
      <button type="button" :disabled="page >= pageCount - 1" @click="goToPage(page + 1)">
        下一頁
      </button>
    </nav>

    <ReviewHistoryPanel v-if="historyId !== null" :review-id="historyId" @close="historyId = null" />
  </section>
</template>

<style scoped>
.reviews__toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: flex-end;
  margin-bottom: var(--spacing-md);
}

.reviews__field,
.review__field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.reviews__field select,
.reviews__field input,
.reviews__button,
.review__field textarea {
  padding: 0 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-family: inherit;
  font-size: var(--font-size-sm);
}

.reviews__field select,
.reviews__field input,
.reviews__button {
  height: 38px;
}

.reviews__field input {
  width: 110px;
}

.review__field textarea {
  padding: var(--spacing-sm);
  resize: vertical;
}

.reviews__total {
  align-self: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.reviews__notice {
  margin: 0 0 var(--spacing-md);
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  border-left-width: 4px;
  background: var(--color-surface);
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
}

.reviews__notice--error {
  border-left-color: var(--color-error);
}

.reviews__notice--success {
  border-left-color: var(--color-accent-secondary);
}

.reviews__state {
  padding: var(--spacing-lg);
  text-align: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.reviews__list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
  margin: 0;
  padding: 0;
  list-style: none;
}

.review {
  padding: var(--spacing-md);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-sm);
  min-width: 0;
}

.review__header {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: center;
}

.review__course {
  color: var(--color-text-primary);
}

.review__meta {
  margin: 0;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.review__badge,
.review__chip {
  padding: 2px 8px;
  border-radius: var(--radius-full);
  background: var(--color-tag-bg);
  color: var(--color-tag-text);
  font-size: var(--font-size-xs);
}

.review__badge {
  border: 1px solid var(--color-text-muted);
  font-weight: 700;
}

.review__content {
  margin: var(--spacing-sm) 0;
  font-size: var(--font-size-sm);
  line-height: 1.8;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  color: var(--color-text-primary);
}

.review__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0 0 var(--spacing-sm);
}

.review__judgments {
  display: grid;
  gap: 4px;
  max-width: 560px;
  margin: 0 0 var(--spacing-sm);
  padding: 0;
  list-style: none;
}

/* label | answer | confidence bar | percent: aligned columns across the five rows */
.judgment {
  display: grid;
  grid-template-columns: 11em 4.5em minmax(80px, 1fr) 3em;
  gap: var(--spacing-sm);
  align-items: center;
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
}

.judgment__answer {
  font-weight: 700;
  color: var(--color-text-primary);
}

.judgment__percent {
  text-align: right;
}

.judgment__bar {
  display: block;
  height: 8px;
  border-radius: var(--radius-full);
  background: var(--color-background-alt);
  overflow: hidden;
}

.judgment__fill {
  display: block;
  height: 100%;
  background: var(--color-accent-primary);
}

.review__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  margin-top: var(--spacing-sm);
}

.review__actions button,
.reviews__pager button {
  min-width: 88px;
  height: 38px;
  padding: 0 14px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.review__actions button:disabled,
.reviews__pager button:disabled {
  opacity: 0.5;
  cursor: default;
}

.review__confirm {
  margin-top: var(--spacing-sm);
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  background: var(--color-background-alt);
}

.review__confirm-text {
  margin: 0 0 var(--spacing-sm);
  font-size: var(--font-size-sm);
  font-weight: 700;
  color: var(--color-text-primary);
}

.reviews__pager {
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
  justify-content: center;
  padding-top: var(--spacing-md);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

@media (max-width: 520px) {
  .judgment {
    grid-template-columns: minmax(0, 1fr) 56px;
  }

  .judgment__answer {
    text-align: right;
  }

  .judgment__bar,
  .judgment__percent {
    grid-row: 2;
  }

  .judgment__bar {
    grid-column: 1;
  }

  .judgment__percent {
    grid-column: 2;
  }
}
</style>
