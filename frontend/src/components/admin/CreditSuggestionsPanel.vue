<script setup lang="ts">
import type { CreditSuggestion, CreditSuggestionStatus } from '@/api/adminModeration'
import { computed, onMounted, ref, watch } from 'vue'
import {
  confirmCreditSuggestion,
  listCreditSuggestions,
  rejectCreditSuggestion,
  revokeCreditSuggestion,
} from '@/api/adminModeration'
import { ApiError } from '@/api/client'
import { reasonLabel } from '@/utils/moderationLabels'

type CreditAction = 'confirm' | 'reject' | 'revoke'

const props = defineProps<{
  status: CreditSuggestionStatus
}>()

const emit = defineEmits<{
  'update:status': [status: CreditSuggestionStatus]
  'openUser': [userId: string]
}>()

const PAGE_SIZE = 25
const STATUS_LABELS: Record<CreditSuggestionStatus, string> = {
  suggested: '待確認',
  confirmed: '已確認',
  rejected: '已駁回',
  revoked: '已撤銷',
}
const STATUS_OPTIONS = Object.keys(STATUS_LABELS) as CreditSuggestionStatus[]
const ACTION_LABELS: Record<CreditAction, string> = { confirm: '確認', reject: '駁回', revoke: '撤銷' }

const items = ref<CreditSuggestion[]>([])
const total = ref(0)
const page = ref(0)
const isLoading = ref(false)
const loadFailed = ref(false)
const notice = ref<{ kind: 'success' | 'error', text: string } | null>(null)
const confirming = ref<{ id: number, action: CreditAction } | null>(null)
const textDraft = ref('')
const draftError = ref('')
const isSaving = ref(false)

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))

function formatTime(value: string | null): string {
  return value ? new Date(value).toLocaleString('zh-TW', { hour12: false }) : '—'
}

async function load(): Promise<void> {
  isLoading.value = true
  loadFailed.value = false
  try {
    const result = await listCreditSuggestions({
      status: props.status,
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

function start(item: CreditSuggestion, action: CreditAction): void {
  confirming.value = { id: item.id, action }
  textDraft.value = ''
  draftError.value = ''
}

function cancel(): void {
  confirming.value = null
  textDraft.value = ''
  draftError.value = ''
}

async function submit(item: CreditSuggestion): Promise<void> {
  const pending = confirming.value
  if (!pending || isSaving.value)
    return

  const text = textDraft.value.trim()
  if (pending.action === 'revoke' && !text) {
    draftError.value = '請填寫撤銷原因'
    return
  }

  isSaving.value = true
  notice.value = null
  try {
    if (pending.action === 'confirm')
      await confirmCreditSuggestion(item.id, text || null)
    else if (pending.action === 'reject')
      await rejectCreditSuggestion(item.id, text || null)
    else
      await revokeCreditSuggestion(item.id, text)
    notice.value = { kind: 'success', text: `扣分建議 #${item.id} 已${ACTION_LABELS[pending.action]}。` }
    cancel()
    await load()
  }
  catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      notice.value = { kind: 'error', text: '扣分建議已更新，請重新整理' }
      cancel()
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

watch(() => props.status, () => {
  page.value = 0
  cancel()
  load()
})

watch(page, load)
onMounted(load)
</script>

<template>
  <section class="credits" aria-label="扣分建議">
    <div class="credits__toolbar">
      <label class="credits__field">
        狀態
        <select :value="status" aria-label="狀態篩選" @change="emit('update:status', ($event.target as HTMLSelectElement).value as CreditSuggestionStatus)">
          <option v-for="option in STATUS_OPTIONS" :key="option" :value="option">
            {{ STATUS_LABELS[option] }}
          </option>
        </select>
      </label>
      <button type="button" class="credits__button" :disabled="isLoading" @click="load">
        {{ isLoading ? '載入中...' : '重新整理' }}
      </button>
      <span class="credits__total">共 {{ total }} 筆</span>
    </div>

    <p v-if="notice" class="credits__notice" :class="`credits__notice--${notice.kind}`" :role="notice.kind === 'error' ? 'alert' : 'status'">
      {{ notice.kind === 'error' ? '錯誤：' : '完成：' }}{{ notice.text }}
    </p>

    <p v-if="isLoading && items.length === 0" class="credits__state">
      載入中...
    </p>
    <p v-else-if="loadFailed" class="credits__state">
      無法載入扣分建議。
    </p>
    <p v-else-if="items.length === 0" class="credits__state">
      目前沒有符合條件的扣分建議。
    </p>

    <ul class="credits__list">
      <li v-for="item in items" :key="item.id" class="credit" data-test="credit">
        <header class="credit__header">
          <strong>{{ item.userDisplayName ?? '匿名使用者' }}</strong>
          <button type="button" class="credit__link" data-action="open-user" @click="emit('openUser', item.userId)">
            積分與信用
          </button>
          <span class="credit__meta">{{ item.courseTitle }}</span>
          <span class="credit__meta">評論 #{{ item.reviewId }}（版本 {{ item.reviewVersion }}）</span>
          <span class="credit__badge">{{ STATUS_LABELS[item.status] }}</span>
        </header>

        <p class="credit__content">
          {{ item.reviewContent ?? '（評論已刪除或無內容）' }}
        </p>

        <p class="credit__chips" aria-label="原因">
          <span v-for="code in item.reasonCodes" :key="code" class="credit__chip">{{ reasonLabel(code) }}</span>
        </p>

        <p class="credit__meta">
          建立 {{ formatTime(item.createdAt) }}
          <template v-if="item.decidedAt">
            ；處理 {{ formatTime(item.decidedAt) }}
          </template>
          <template v-if="item.revokedAt">
            ；撤銷 {{ formatTime(item.revokedAt) }}
          </template>
        </p>
        <p v-if="item.decisionNote" class="credit__meta">
          備註：{{ item.decisionNote }}
        </p>
        <p v-if="item.revokeReason" class="credit__meta">
          撤銷原因：{{ item.revokeReason }}
        </p>

        <div v-if="item.status === 'suggested' || item.status === 'confirmed'" class="credit__actions">
          <template v-if="item.status === 'suggested'">
            <button type="button" data-action="confirm" :disabled="isSaving" @click="start(item, 'confirm')">
              確認
            </button>
            <button type="button" data-action="reject" :disabled="isSaving" @click="start(item, 'reject')">
              駁回
            </button>
          </template>
          <button v-else type="button" data-action="revoke" :disabled="isSaving" @click="start(item, 'revoke')">
            撤銷
          </button>
        </div>

        <form v-if="confirming?.id === item.id" class="credit__confirm" @submit.prevent="submit(item)">
          <p class="credit__confirm-text">
            確定要{{ ACTION_LABELS[confirming.action] }}這筆扣分建議嗎？
          </p>
          <label class="credit__field">
            {{ confirming.action === 'revoke' ? '撤銷原因（必填）' : '備註（選填）' }}
            <textarea v-model="textDraft" rows="2" maxlength="2000" :aria-required="confirming.action === 'revoke'" />
          </label>
          <p v-if="draftError" class="credit__error" role="alert">
            {{ draftError }}
          </p>
          <div class="credit__actions">
            <button type="submit" data-action="submit" :disabled="isSaving">
              {{ isSaving ? '送出中...' : `確認${ACTION_LABELS[confirming.action]}` }}
            </button>
            <button type="button" data-action="cancel" :disabled="isSaving" @click="cancel">
              取消
            </button>
          </div>
        </form>
      </li>
    </ul>

    <nav v-if="pageCount > 1" class="credits__pager" aria-label="分頁">
      <button type="button" :disabled="page === 0" @click="goToPage(page - 1)">
        上一頁
      </button>
      <span>{{ page + 1 }} / {{ pageCount }}</span>
      <button type="button" :disabled="page >= pageCount - 1" @click="goToPage(page + 1)">
        下一頁
      </button>
    </nav>
  </section>
</template>

<style scoped>
.credits__toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: flex-end;
  margin-bottom: var(--spacing-md);
}

.credits__field,
.credit__field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.credits__field select,
.credits__button,
.credit__field textarea {
  padding: 0 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-family: inherit;
  font-size: var(--font-size-sm);
}

.credits__field select,
.credits__button {
  height: 38px;
}

.credit__field textarea {
  padding: var(--spacing-sm);
  resize: vertical;
}

.credits__total {
  align-self: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.credits__notice {
  margin: 0 0 var(--spacing-md);
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  border-left-width: 4px;
  background: var(--color-surface);
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
}

.credits__notice--error {
  border-left-color: var(--color-error);
}

.credits__notice--success {
  border-left-color: var(--color-accent-secondary);
}

.credits__state {
  padding: var(--spacing-lg);
  text-align: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.credits__list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
  margin: 0;
  padding: 0;
  list-style: none;
}

.credit {
  min-width: 0;
  padding: var(--spacing-md);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-sm);
}

.credit__header {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: center;
  color: var(--color-text-primary);
}

.credit__link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--color-accent-primary);
  font-size: var(--font-size-xs);
  text-decoration: underline;
  cursor: pointer;
}

.credit__meta {
  margin: 4px 0 0;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.credit__header .credit__meta {
  margin: 0;
}

.credit__badge,
.credit__chip {
  padding: 2px 8px;
  border-radius: var(--radius-full);
  background: var(--color-tag-bg);
  color: var(--color-tag-text);
  font-size: var(--font-size-xs);
}

.credit__badge {
  border: 1px solid var(--color-text-muted);
  font-weight: 700;
}

.credit__content {
  margin: var(--spacing-sm) 0;
  font-size: var(--font-size-sm);
  line-height: 1.8;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  color: var(--color-text-primary);
}

.credit__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0 0 var(--spacing-sm);
}

.credit__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  margin-top: var(--spacing-sm);
}

.credit__actions button,
.credits__pager button {
  min-width: 88px;
  height: 38px;
  padding: 0 14px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.credit__actions button:disabled,
.credits__pager button:disabled {
  opacity: 0.5;
  cursor: default;
}

.credit__confirm {
  margin-top: var(--spacing-sm);
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  background: var(--color-background-alt);
}

.credit__confirm-text {
  margin: 0 0 var(--spacing-sm);
  font-size: var(--font-size-sm);
  font-weight: 700;
  color: var(--color-text-primary);
}

.credit__error {
  margin: 4px 0 0;
  font-size: var(--font-size-sm);
  color: var(--color-error);
}

.credits__pager {
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
  justify-content: center;
  padding-top: var(--spacing-md);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}
</style>
