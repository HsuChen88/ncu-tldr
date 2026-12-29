<script setup lang="ts">
import type { UserCredit } from '@/api/adminModeration'
import type { AdminPointEntry } from '@/api/points'
import { computed, onMounted, ref, watch } from 'vue'
import { getUserCredit } from '@/api/adminModeration'
import { ApiError } from '@/api/client'
import { listPointLedger, revokePointEntry } from '@/api/points'
import { formatPointAmount, pointEntryState, pointReasonLabel } from '@/utils/pointLabels'

const props = defineProps<{
  userId?: string
}>()

const emit = defineEmits<{
  'update:userId': [userId: string | undefined]
}>()

const PAGE_SIZE = 25
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

const items = ref<AdminPointEntry[]>([])
const total = ref(0)
const page = ref(0)
const isLoading = ref(false)
const loadFailed = ref(false)
const userDraft = ref(props.userId ?? '')
const userError = ref('')
const credit = ref<UserCredit | null>(null)
const notice = ref<{ kind: 'success' | 'error', text: string } | null>(null)
const revokingId = ref<number | null>(null)
const reasonDraft = ref('')
const reasonError = ref('')
const isSaving = ref(false)

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))

function formatTime(value: string): string {
  return new Date(value).toLocaleString('zh-TW', { hour12: false })
}

async function loadCredit(): Promise<void> {
  credit.value = null
  if (!props.userId)
    return
  try {
    credit.value = await getUserCredit(props.userId)
  }
  catch {
    credit.value = null
  }
}

async function load(): Promise<void> {
  isLoading.value = true
  loadFailed.value = false
  try {
    const result = await listPointLedger({ userId: props.userId, limit: PAGE_SIZE, offset: page.value * PAGE_SIZE })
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

function applyUserFilter(): void {
  const value = userDraft.value.trim()
  if (value && !UUID_PATTERN.test(value)) {
    userError.value = '請輸入完整的使用者 ID'
    return
  }
  userError.value = ''
  emit('update:userId', value || undefined)
}

function clearUserFilter(): void {
  userDraft.value = ''
  userError.value = ''
  emit('update:userId', undefined)
}

function filterByUser(entry: AdminPointEntry): void {
  userDraft.value = entry.userId
  emit('update:userId', entry.userId)
}

function canRevoke(entry: AdminPointEntry): boolean {
  return entry.reversesEntryId == null && !entry.isRevoked && entry.reasonCode !== 'shop_purchase'
}

function startRevoke(entry: AdminPointEntry): void {
  revokingId.value = entry.id
  reasonDraft.value = ''
  reasonError.value = ''
}

function cancelRevoke(): void {
  revokingId.value = null
  reasonDraft.value = ''
  reasonError.value = ''
}

async function submitRevoke(entry: AdminPointEntry): Promise<void> {
  if (isSaving.value)
    return
  const reason = reasonDraft.value.trim()
  if (!reason) {
    reasonError.value = '請填寫撤銷原因'
    return
  }
  isSaving.value = true
  notice.value = null
  try {
    await revokePointEntry(entry.id, reason)
    notice.value = { kind: 'success', text: `積分紀錄 #${entry.id} 已撤銷。` }
    cancelRevoke()
    await Promise.all([load(), loadCredit()])
  }
  catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      notice.value = { kind: 'error', text: '這筆積分已被撤銷，請重新整理' }
      cancelRevoke()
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

watch(() => props.userId, (value) => {
  userDraft.value = value ?? ''
  page.value = 0
  cancelRevoke()
  load()
  loadCredit()
})

watch(page, load)
onMounted(() => {
  load()
  loadCredit()
})
</script>

<template>
  <section class="ledger" aria-label="積分帳本">
    <form class="ledger__toolbar" @submit.prevent="applyUserFilter">
      <label class="ledger__field">
        使用者 ID
        <input v-model="userDraft" type="text" placeholder="全部使用者" aria-label="使用者 ID 篩選">
      </label>
      <button type="submit" class="ledger__button">
        篩選
      </button>
      <button v-if="userId" type="button" class="ledger__button" @click="clearUserFilter">
        清除
      </button>
      <button type="button" class="ledger__button" :disabled="isLoading" @click="load">
        {{ isLoading ? '載入中...' : '重新整理' }}
      </button>
      <span class="ledger__total">共 {{ total }} 筆</span>
    </form>
    <p v-if="userError" class="ledger__error" role="alert">
      {{ userError }}
    </p>

    <dl v-if="credit" class="ledger__summary" data-test="credit-summary">
      <div>
        <dt>積分餘額</dt>
        <dd>{{ credit.pointsBalance }}</dd>
      </div>
      <div>
        <dt>信用分數</dt>
        <dd>{{ credit.creditScore }}</dd>
      </div>
      <div>
        <dt>已確認扣分</dt>
        <dd>{{ credit.confirmedPenalties }} 筆</dd>
      </div>
      <div>
        <dt>待確認扣分建議</dt>
        <dd>{{ credit.suggestedPenalties }} 筆</dd>
      </div>
    </dl>

    <p v-if="notice" class="ledger__notice" :class="`ledger__notice--${notice.kind}`" :role="notice.kind === 'error' ? 'alert' : 'status'">
      {{ notice.kind === 'error' ? '錯誤：' : '完成：' }}{{ notice.text }}
    </p>

    <p v-if="isLoading && items.length === 0" class="ledger__state">
      載入中...
    </p>
    <p v-else-if="loadFailed" class="ledger__state">
      無法載入積分帳本。
    </p>
    <p v-else-if="items.length === 0" class="ledger__state">
      目前沒有積分紀錄。
    </p>

    <ul class="ledger__list">
      <li
        v-for="entry in items"
        :key="entry.id"
        class="entry"
        :class="{ 'entry--muted': entry.isRevoked || entry.reversesEntryId != null }"
        data-test="entry"
      >
        <div class="entry__main">
          <span class="entry__amount" :class="entry.amount > 0 ? 'entry__amount--plus' : 'entry__amount--minus'">
            {{ formatPointAmount(entry.amount) }}
          </span>
          <div class="entry__body">
            <p class="entry__title">
              {{ pointReasonLabel(entry.reasonCode) }}
              <span class="entry__badge">{{ pointEntryState(entry) }}</span>
            </p>
            <p class="entry__meta">
              #{{ entry.id }} · {{ formatTime(entry.createdAt) }}
              <template v-if="entry.reversesEntryId != null">
                · 撤銷 #{{ entry.reversesEntryId }}
              </template>
            </p>
            <p class="entry__meta">
              <button type="button" class="entry__link" @click="filterByUser(entry)">
                {{ entry.userDisplayName ?? '匿名使用者' }}
              </button>
              <template v-if="entry.courseTitle">
                · {{ entry.courseTitle }}
              </template>
              <template v-if="entry.reviewId != null">
                · 評論 #{{ entry.reviewId }}（版本 {{ entry.reviewVersion }}）
              </template>
            </p>
            <p v-if="entry.note" class="entry__meta">
              原因：{{ entry.note }}
            </p>
          </div>
          <button
            v-if="canRevoke(entry) && revokingId !== entry.id"
            type="button"
            class="entry__action"
            data-action="revoke"
            :disabled="isSaving"
            @click="startRevoke(entry)"
          >
            撤銷
          </button>
        </div>

        <form v-if="revokingId === entry.id" class="entry__confirm" @submit.prevent="submitRevoke(entry)">
          <p class="entry__confirm-text">
            確定要撤銷這筆 {{ formatPointAmount(entry.amount) }} 積分嗎？同一版本的評論之後不會自動補發這一項。
          </p>
          <label class="ledger__field">
            撤銷原因（必填）
            <textarea v-model="reasonDraft" rows="2" maxlength="2000" aria-required="true" />
          </label>
          <p v-if="reasonError" class="ledger__error" role="alert">
            {{ reasonError }}
          </p>
          <div class="entry__confirm-actions">
            <button type="submit" class="entry__action" data-action="submit" :disabled="isSaving">
              {{ isSaving ? '送出中...' : '確認撤銷' }}
            </button>
            <button type="button" class="entry__action" data-action="cancel" :disabled="isSaving" @click="cancelRevoke">
              取消
            </button>
          </div>
        </form>
      </li>
    </ul>

    <nav v-if="pageCount > 1" class="ledger__pager" aria-label="分頁">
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
.ledger__toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: flex-end;
  margin-bottom: var(--spacing-md);
}

.ledger__field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.ledger__field input,
.ledger__field textarea,
.ledger__button {
  padding: 0 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-family: inherit;
  font-size: var(--font-size-sm);
}

.ledger__field input {
  width: min(340px, 80vw);
  height: 38px;
}

.ledger__button {
  height: 38px;
}

.ledger__field textarea {
  padding: var(--spacing-sm);
  resize: vertical;
}

.ledger__total {
  align-self: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.ledger__error {
  margin: 0 0 var(--spacing-sm);
  font-size: var(--font-size-sm);
  color: var(--color-error);
}

.ledger__summary {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: var(--spacing-sm);
  margin: 0 0 var(--spacing-md);
}

.ledger__summary div {
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-sm);
}

.ledger__summary dt {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.ledger__summary dd {
  margin: 2px 0 0;
  font-size: var(--font-size-lg);
  font-weight: 800;
  color: var(--color-text-primary);
}

.ledger__notice {
  margin: 0 0 var(--spacing-md);
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  border-left-width: 4px;
  background: var(--color-surface);
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
}

.ledger__notice--error {
  border-left-color: var(--color-error);
}

.ledger__notice--success {
  border-left-color: var(--color-accent-secondary);
}

.ledger__state {
  padding: var(--spacing-lg);
  text-align: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.ledger__list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-sm);
  margin: 0;
  padding: 0;
  list-style: none;
}

.entry {
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-sm);
}

.entry--muted {
  background: var(--color-background-alt);
  box-shadow: none;
}

.entry__main {
  display: flex;
  gap: var(--spacing-md);
  align-items: center;
}

.entry__amount {
  flex: none;
  min-width: 52px;
  font-size: var(--font-size-lg);
  font-weight: 800;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.entry__amount--plus {
  color: var(--color-accent-secondary);
}

.entry__amount--minus {
  color: var(--color-error);
}

.entry__body {
  flex: 1;
  min-width: 0;
}

.entry__title {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: center;
  margin: 0;
  font-size: var(--font-size-sm);
  font-weight: 700;
  color: var(--color-text-primary);
}

.entry__badge {
  padding: 1px 8px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-text-muted);
  background: var(--color-tag-bg);
  color: var(--color-tag-text);
  font-size: var(--font-size-xs);
  font-weight: 500;
}

.entry__meta {
  margin: 2px 0 0;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  overflow-wrap: anywhere;
}

.entry__link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--color-accent-primary);
  font-size: inherit;
  text-decoration: underline;
  cursor: pointer;
}

.entry__action,
.ledger__pager button {
  flex: none;
  min-width: 72px;
  height: 36px;
  padding: 0 14px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.entry__action:disabled,
.ledger__pager button:disabled {
  opacity: 0.5;
  cursor: default;
}

.entry__confirm {
  margin-top: var(--spacing-sm);
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  background: var(--color-background-alt);
}

.entry__confirm-text {
  margin: 0 0 var(--spacing-sm);
  font-size: var(--font-size-sm);
  font-weight: 700;
  color: var(--color-text-primary);
}

.entry__confirm-actions {
  display: flex;
  gap: var(--spacing-sm);
  margin-top: var(--spacing-sm);
}

.ledger__pager {
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
  justify-content: center;
  padding-top: var(--spacing-md);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}
</style>
