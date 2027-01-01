<script setup lang="ts">
import type { CreditEntry, CreditUser } from '@/api/adminCredit'
import { computed, onMounted, ref, watch } from 'vue'
import {
  adjustCredit,
  CREDIT_SCORE_MAX,
  getCreditUser,
  listCreditLedger,
  listCreditUsers,
  revokeCreditEntry,
} from '@/api/adminCredit'
import { ApiError } from '@/api/client'

const props = defineProps<{
  userId?: string
}>()

const emit = defineEmits<{
  'update:userId': [userId: string | undefined]
}>()

const USER_PAGE_SIZE = 20
const LEDGER_PAGE_SIZE = 20

// 使用者清單
const users = ref<CreditUser[]>([])
const userTotal = ref(0)
const userPage = ref(0)
const searchDraft = ref('')
const search = ref('')
const usersLoading = ref(false)
const usersFailed = ref(false)

// 選取的使用者
const selected = ref<CreditUser | null>(null)
const selectedMissing = ref(false)

// 稽核紀錄
const entries = ref<CreditEntry[]>([])
const entryTotal = ref(0)
const entryPage = ref(0)
const entriesLoading = ref(false)
const entriesFailed = ref(false)

// 手動調整
const direction = ref<'plus' | 'minus'>('minus')
const amountDraft = ref<string | number>('')
const adjustReason = ref('')
const adjustError = ref('')

// 撤銷
const revokingId = ref<number | null>(null)
const revokeReason = ref('')
const revokeError = ref('')

const isSaving = ref(false)
const notice = ref<{ kind: 'success' | 'error', text: string } | null>(null)

const userPageCount = computed(() => Math.max(1, Math.ceil(userTotal.value / USER_PAGE_SIZE)))
const entryPageCount = computed(() => Math.max(1, Math.ceil(entryTotal.value / LEDGER_PAGE_SIZE)))

function formatTime(value: string): string {
  return new Date(value).toLocaleString('zh-TW', { hour12: false })
}

function formatDelta(value: number): string {
  return value > 0 ? `+${value}` : String(value)
}

function scoreTier(score: number): 'good' | 'warn' | 'danger' {
  if (score >= 80)
    return 'good'
  return score >= 50 ? 'warn' : 'danger'
}

function entryLabel(entry: CreditEntry): string {
  if (entry.reasonCode === 'penalty')
    return entry.reversesEntryId != null ? '扣分撤銷' : '確認扣分'
  return entry.reversesEntryId != null ? '撤銷手動調整' : '手動調整'
}

function canRevoke(entry: CreditEntry): boolean {
  return entry.reasonCode === 'admin_adjustment' && entry.reversesEntryId == null && !entry.isReversed
}

async function loadUsers(): Promise<void> {
  usersLoading.value = true
  usersFailed.value = false
  try {
    const result = await listCreditUsers({ q: search.value || undefined, limit: USER_PAGE_SIZE, offset: userPage.value * USER_PAGE_SIZE })
    users.value = result.items
    userTotal.value = result.total
  }
  catch {
    usersFailed.value = true
    users.value = []
    userTotal.value = 0
  }
  finally {
    usersLoading.value = false
  }
}

async function loadSelected(): Promise<void> {
  selectedMissing.value = false
  if (!props.userId) {
    selected.value = null
    return
  }
  try {
    selected.value = await getCreditUser(props.userId)
  }
  catch {
    selected.value = null
    selectedMissing.value = true
  }
}

async function loadEntries(): Promise<void> {
  entriesLoading.value = true
  entriesFailed.value = false
  try {
    const result = await listCreditLedger({ userId: props.userId, limit: LEDGER_PAGE_SIZE, offset: entryPage.value * LEDGER_PAGE_SIZE })
    entries.value = result.items
    entryTotal.value = result.total
  }
  catch {
    entriesFailed.value = true
    entries.value = []
    entryTotal.value = 0
  }
  finally {
    entriesLoading.value = false
  }
}

function applySearch(): void {
  search.value = searchDraft.value.trim()
  if (userPage.value === 0)
    loadUsers()
  else
    userPage.value = 0
}

function selectUser(userId: string | undefined): void {
  emit('update:userId', userId)
}

function resetForms(): void {
  amountDraft.value = ''
  adjustReason.value = ''
  adjustError.value = ''
  direction.value = 'minus'
  cancelRevoke()
}

async function refreshAfterChange(): Promise<void> {
  await Promise.all([loadSelected(), loadEntries(), loadUsers()])
}

async function submitAdjust(): Promise<void> {
  if (isSaving.value || !props.userId)
    return
  const amount = Number(amountDraft.value)
  if (!Number.isInteger(amount) || amount < 1 || amount > CREDIT_SCORE_MAX) {
    adjustError.value = `請輸入 1–${CREDIT_SCORE_MAX} 的整數`
    return
  }
  const reason = adjustReason.value.trim()
  if (!reason) {
    adjustError.value = '請填寫調整原因'
    return
  }
  adjustError.value = ''
  isSaving.value = true
  notice.value = null
  const delta = direction.value === 'plus' ? amount : -amount
  try {
    const entry = await adjustCredit(props.userId, delta, reason)
    const capped = entry.appliedDelta !== entry.requestedDelta
    notice.value = {
      kind: 'success',
      text: capped
        ? `要求 ${formatDelta(delta)}，因分數範圍 0–${CREDIT_SCORE_MAX} 實際 ${formatDelta(entry.appliedDelta)}，目前 ${entry.scoreAfter} 分。`
        : `已調整 ${formatDelta(entry.appliedDelta)}，目前 ${entry.scoreAfter} 分。`,
    }
    resetForms()
    entryPage.value = 0
    await refreshAfterChange()
  }
  catch {
    notice.value = { kind: 'error', text: '調整失敗，請稍後再試。' }
  }
  finally {
    isSaving.value = false
  }
}

function startRevoke(entry: CreditEntry): void {
  revokingId.value = entry.id
  revokeReason.value = ''
  revokeError.value = ''
}

function cancelRevoke(): void {
  revokingId.value = null
  revokeReason.value = ''
  revokeError.value = ''
}

async function submitRevoke(entry: CreditEntry): Promise<void> {
  if (isSaving.value)
    return
  const reason = revokeReason.value.trim()
  if (!reason) {
    revokeError.value = '請填寫撤銷原因'
    return
  }
  isSaving.value = true
  notice.value = null
  try {
    const reversal = await revokeCreditEntry(entry.id, reason)
    notice.value = { kind: 'success', text: `已撤銷紀錄 #${entry.id}（${formatDelta(reversal.appliedDelta)}），目前 ${reversal.scoreAfter} 分。` }
    cancelRevoke()
    entryPage.value = 0
    await refreshAfterChange()
  }
  catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      notice.value = { kind: 'error', text: '這筆紀錄已被撤銷，請重新整理' }
      cancelRevoke()
      await loadEntries()
    }
    else {
      notice.value = { kind: 'error', text: '撤銷失敗，請稍後再試。' }
    }
  }
  finally {
    isSaving.value = false
  }
}

watch(() => props.userId, () => {
  notice.value = null
  resetForms()
  entryPage.value = 0
  loadSelected()
  loadEntries()
})

watch(userPage, loadUsers)
watch(entryPage, loadEntries)

onMounted(() => {
  loadUsers()
  loadSelected()
  loadEntries()
})
</script>

<template>
  <section class="credit" aria-label="信用分數管理">
    <div class="credit__users">
      <form class="credit__search" role="search" @submit.prevent="applySearch">
        <input
          v-model="searchDraft"
          type="search"
          placeholder="搜尋暱稱或 email"
          aria-label="搜尋使用者"
          maxlength="255"
        >
        <button type="submit" class="credit__button">
          搜尋
        </button>
      </form>
      <p class="credit__hint">
        依信用分數由低到高 · 共 {{ userTotal }} 人
      </p>

      <p v-if="usersLoading && users.length === 0" class="credit__state">
        載入中...
      </p>
      <p v-else-if="usersFailed" class="credit__state">
        無法載入使用者。
      </p>
      <p v-else-if="users.length === 0" class="credit__state">
        找不到使用者。
      </p>

      <ul class="credit__user-list">
        <li v-for="user in users" :key="user.userId">
          <button
            type="button"
            class="user-row"
            :class="{ 'user-row--active': user.userId === userId }"
            :aria-pressed="user.userId === userId"
            data-test="user-row"
            @click="selectUser(user.userId)"
          >
            <span class="user-row__score" :class="`tier--${scoreTier(user.creditScore)}`">{{ user.creditScore }}</span>
            <span class="user-row__body">
              <span class="user-row__name">
                {{ user.displayName }}
                <span v-if="!user.isActive" class="credit__badge">已停用</span>
              </span>
              <span class="user-row__email">{{ user.email }}</span>
              <span v-if="user.confirmedPenalties || user.suggestedPenalties" class="user-row__meta">
                扣分 {{ user.confirmedPenalties }} 筆<template v-if="user.suggestedPenalties"> · 待確認 {{ user.suggestedPenalties }} 筆</template>
              </span>
            </span>
          </button>
        </li>
      </ul>

      <nav v-if="userPageCount > 1" class="credit__pager" aria-label="使用者分頁">
        <button type="button" :disabled="userPage === 0" @click="userPage--">
          上一頁
        </button>
        <span>{{ userPage + 1 }} / {{ userPageCount }}</span>
        <button type="button" :disabled="userPage >= userPageCount - 1" @click="userPage++">
          下一頁
        </button>
      </nav>
    </div>

    <div class="credit__detail">
      <p v-if="notice" class="credit__notice" :class="`credit__notice--${notice.kind}`" :role="notice.kind === 'error' ? 'alert' : 'status'">
        {{ notice.kind === 'error' ? '錯誤：' : '完成：' }}{{ notice.text }}
      </p>

      <p v-if="selectedMissing" class="credit__state" role="alert">
        找不到這位使用者。
        <button type="button" class="credit__link" @click="selectUser(undefined)">
          查看全部紀錄
        </button>
      </p>

      <div v-if="selected" class="profile" data-test="profile">
        <div class="profile__head">
          <div class="gauge" :class="`tier--${scoreTier(selected.creditScore)}`" :style="{ '--fill': `${selected.creditScore}%` }">
            <span class="gauge__value">{{ selected.creditScore }}</span>
            <span class="gauge__max">/ {{ CREDIT_SCORE_MAX }}</span>
          </div>
          <div class="profile__who">
            <h2 class="profile__name">
              {{ selected.displayName }}
            </h2>
            <p class="profile__meta">
              {{ selected.email }}
            </p>
            <p class="profile__meta">
              已確認扣分 {{ selected.confirmedPenalties }} 筆 · 待確認 {{ selected.suggestedPenalties }} 筆
              <template v-if="selected.lastChangedAt">
                · 最後變動 {{ formatTime(selected.lastChangedAt) }}
              </template>
            </p>
          </div>
          <button type="button" class="credit__button" @click="selectUser(undefined)">
            查看全部紀錄
          </button>
        </div>

        <form class="adjust" data-test="adjust-form" @submit.prevent="submitAdjust">
          <fieldset class="adjust__direction">
            <legend>手動調整</legend>
            <label :class="{ 'adjust__chip--active': direction === 'minus' }" class="adjust__chip">
              <input v-model="direction" type="radio" value="minus" name="credit-direction"> 扣分
            </label>
            <label :class="{ 'adjust__chip--active': direction === 'plus' }" class="adjust__chip">
              <input v-model="direction" type="radio" value="plus" name="credit-direction"> 加分
            </label>
          </fieldset>
          <label class="credit__field">
            分數
            <input v-model="amountDraft" type="number" min="1" :max="CREDIT_SCORE_MAX" step="1" inputmode="numeric" aria-required="true">
          </label>
          <label class="credit__field credit__field--grow">
            原因（必填，會寫入稽核紀錄）
            <input v-model="adjustReason" type="text" maxlength="2000" aria-required="true">
          </label>
          <button type="submit" class="credit__button credit__button--primary" :disabled="isSaving">
            {{ isSaving ? '送出中...' : '送出' }}
          </button>
          <p v-if="adjustError" class="credit__error" role="alert">
            {{ adjustError }}
          </p>
        </form>
      </div>

      <div class="audit">
        <div class="audit__head">
          <h3 class="audit__title">
            {{ selected ? '稽核紀錄' : '全部使用者的信用紀錄' }}
          </h3>
          <span class="credit__hint">共 {{ entryTotal }} 筆</span>
          <button type="button" class="credit__button" :disabled="entriesLoading" @click="loadEntries">
            {{ entriesLoading ? '載入中...' : '重新整理' }}
          </button>
        </div>

        <p v-if="entriesLoading && entries.length === 0" class="credit__state">
          載入中...
        </p>
        <p v-else-if="entriesFailed" class="credit__state">
          無法載入信用紀錄。
        </p>
        <p v-else-if="entries.length === 0" class="credit__state">
          目前沒有信用紀錄。
        </p>

        <ol class="audit__list">
          <li
            v-for="entry in entries"
            :key="entry.id"
            class="record"
            :class="{ 'record--muted': entry.isReversed || entry.reversesEntryId != null }"
            data-test="credit-entry"
          >
            <div class="record__main">
              <span class="record__delta" :class="entry.appliedDelta >= 0 ? 'record__delta--plus' : 'record__delta--minus'">
                {{ formatDelta(entry.appliedDelta) }}
              </span>
              <div class="record__body">
                <p class="record__title">
                  {{ entryLabel(entry) }}
                  <span class="credit__badge">→ {{ entry.scoreAfter }} 分</span>
                  <span v-if="entry.isReversed" class="credit__badge">已撤銷</span>
                  <span v-if="entry.appliedDelta !== entry.requestedDelta" class="credit__badge" data-test="capped">
                    要求 {{ formatDelta(entry.requestedDelta) }}，已達上下限
                  </span>
                </p>
                <p class="record__meta">
                  #{{ entry.id }} · {{ formatTime(entry.createdAt) }}
                  · 操作者 {{ entry.createdByDisplayName ?? '系統' }}
                  <template v-if="entry.reversesEntryId != null">
                    · 撤銷 #{{ entry.reversesEntryId }}
                  </template>
                </p>
                <p class="record__meta">
                  <button v-if="!selected" type="button" class="credit__link" @click="selectUser(entry.userId)">
                    {{ entry.userDisplayName ?? '使用者' }}
                  </button>
                  <template v-if="entry.reviewId != null">
                    <template v-if="!selected">
                      ·
                    </template>
                    評論 #{{ entry.reviewId }}
                  </template>
                  <template v-if="entry.suggestionId != null">
                    · 扣分建議 #{{ entry.suggestionId }}
                  </template>
                </p>
                <p v-if="entry.note" class="record__meta">
                  原因：{{ entry.note }}
                </p>
              </div>
              <button
                v-if="canRevoke(entry) && revokingId !== entry.id"
                type="button"
                class="credit__button"
                data-action="revoke"
                :disabled="isSaving"
                @click="startRevoke(entry)"
              >
                撤銷
              </button>
            </div>

            <form v-if="revokingId === entry.id" class="record__confirm" @submit.prevent="submitRevoke(entry)">
              <p class="record__confirm-text">
                撤銷會另外寫一筆 {{ formatDelta(-entry.appliedDelta) }} 的反向紀錄，原紀錄保留。
              </p>
              <label class="credit__field">
                撤銷原因（必填）
                <textarea v-model="revokeReason" rows="2" maxlength="2000" aria-required="true" />
              </label>
              <p v-if="revokeError" class="credit__error" role="alert">
                {{ revokeError }}
              </p>
              <div class="record__confirm-actions">
                <button type="submit" class="credit__button credit__button--primary" data-action="submit" :disabled="isSaving">
                  {{ isSaving ? '送出中...' : '確認撤銷' }}
                </button>
                <button type="button" class="credit__button" data-action="cancel" :disabled="isSaving" @click="cancelRevoke">
                  取消
                </button>
              </div>
            </form>
          </li>
        </ol>

        <nav v-if="entryPageCount > 1" class="credit__pager" aria-label="紀錄分頁">
          <button type="button" :disabled="entryPage === 0" @click="entryPage--">
            上一頁
          </button>
          <span>{{ entryPage + 1 }} / {{ entryPageCount }}</span>
          <button type="button" :disabled="entryPage >= entryPageCount - 1" @click="entryPage++">
            下一頁
          </button>
        </nav>
      </div>
    </div>
  </section>
</template>

<style scoped>
.credit {
  display: grid;
  grid-template-columns: minmax(260px, 340px) 1fr;
  gap: var(--spacing-lg);
  align-items: start;
}

@media (max-width: 860px) {
  .credit {
    grid-template-columns: 1fr;
  }
}

.credit__search {
  display: flex;
  gap: var(--spacing-sm);
}

.credit__search input,
.credit__field input,
.credit__field textarea,
.credit__button {
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-family: inherit;
  font-size: var(--font-size-sm);
}

.credit__search input {
  flex: 1;
  min-width: 0;
  height: 38px;
  padding: 0 12px;
}

.credit__button {
  flex: none;
  height: 36px;
  padding: 0 14px;
  cursor: pointer;
}

.credit__button--primary {
  border-color: var(--color-accent-primary);
  background: var(--color-accent-primary);
  color: #fff;
  font-weight: 700;
}

.credit__button:disabled {
  opacity: 0.5;
  cursor: default;
}

.credit__hint {
  margin: var(--spacing-xs, 6px) 0 var(--spacing-sm);
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.credit__state {
  padding: var(--spacing-lg);
  text-align: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.credit__error {
  flex-basis: 100%;
  margin: 0;
  font-size: var(--font-size-sm);
  color: var(--color-error);
}

.credit__badge {
  padding: 1px 8px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-text-muted);
  background: var(--color-tag-bg);
  color: var(--color-tag-text);
  font-size: var(--font-size-xs);
  font-weight: 500;
}

.credit__link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--color-accent-primary);
  font-size: inherit;
  text-decoration: underline;
  cursor: pointer;
}

.credit__notice {
  margin: 0 0 var(--spacing-md);
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  border-left-width: 4px;
  background: var(--color-surface);
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
}

.credit__notice--error {
  border-left-color: var(--color-error);
}

.credit__notice--success {
  border-left-color: var(--color-accent-secondary);
}

.credit__pager {
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
  justify-content: center;
  margin-top: var(--spacing-md);
  font-size: var(--font-size-sm);
}

.credit__pager button {
  height: 32px;
  padding: 0 12px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
}

.credit__pager button:disabled {
  opacity: 0.5;
}

/* 分數色階 */
.tier--good {
  --tier: var(--color-accent-secondary);
}

.tier--warn {
  --tier: var(--color-star-filled);
}

.tier--danger {
  --tier: var(--color-error);
}

.credit__user-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.user-row {
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
  width: 100%;
  padding: var(--spacing-sm);
  border: 1px solid transparent;
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-sm);
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.user-row:hover {
  border-color: var(--color-background-alt);
}

.user-row--active {
  border-color: var(--color-accent-primary);
}

.user-row__score {
  flex: none;
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: 3px solid var(--tier);
  color: var(--tier);
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.user-row__body {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.user-row__name {
  display: flex;
  gap: 6px;
  align-items: center;
  font-size: var(--font-size-sm);
  font-weight: 700;
  color: var(--color-text-primary);
}

.user-row__email,
.user-row__meta {
  overflow: hidden;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.profile {
  margin-bottom: var(--spacing-lg);
  padding: var(--spacing-md);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-sm);
}

.profile__head {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-md);
  align-items: center;
}

.gauge {
  flex: none;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 96px;
  height: 96px;
  border-radius: 50%;
  background:
    radial-gradient(closest-side, var(--color-surface) 78%, transparent 80%),
    conic-gradient(var(--tier) var(--fill), var(--color-background-alt) 0);
}

.gauge__value {
  font-size: 1.75rem;
  font-weight: 800;
  line-height: 1;
  color: var(--tier);
  font-variant-numeric: tabular-nums;
}

.gauge__max {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.profile__who {
  flex: 1;
  min-width: 180px;
}

.profile__name {
  margin: 0;
  font-size: var(--font-size-lg);
  font-weight: 800;
  color: var(--color-text-primary);
}

.profile__meta {
  margin: 2px 0 0;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  overflow-wrap: anywhere;
}

.adjust {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: flex-end;
  margin-top: var(--spacing-md);
  padding-top: var(--spacing-md);
  border-top: 1px solid var(--color-background-alt);
}

.adjust__direction {
  display: flex;
  gap: 6px;
  margin: 0;
  padding: 0;
  border: 0;
}

.adjust__direction legend {
  margin-bottom: 4px;
  padding: 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.adjust__chip {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  height: 36px;
  padding: 0 12px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-background-alt);
  font-size: var(--font-size-sm);
  cursor: pointer;
}

.adjust__chip--active {
  border-color: var(--color-accent-primary);
  color: var(--color-accent-primary);
  font-weight: 700;
}

.credit__field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.credit__field input {
  height: 36px;
  padding: 0 10px;
}

.credit__field input[type='number'] {
  width: 90px;
}

.credit__field textarea {
  padding: var(--spacing-sm);
  resize: vertical;
}

.credit__field--grow {
  flex: 1;
  min-width: 200px;
}

.audit__head {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: center;
  margin-bottom: var(--spacing-sm);
}

.audit__head .credit__hint {
  margin: 0;
}

.audit__title {
  margin: 0;
  font-size: var(--font-size-md, 1rem);
  font-weight: 800;
  color: var(--color-text-primary);
}

.audit__list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-sm);
  margin: 0;
  padding: 0;
  list-style: none;
}

.record {
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-sm);
}

.record--muted {
  background: var(--color-background-alt);
  box-shadow: none;
}

.record__main {
  display: flex;
  gap: var(--spacing-md);
  align-items: center;
}

.record__delta {
  flex: none;
  min-width: 52px;
  font-size: var(--font-size-lg);
  font-weight: 800;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.record__delta--plus {
  color: var(--color-accent-secondary);
}

.record__delta--minus {
  color: var(--color-error);
}

.record__body {
  flex: 1;
  min-width: 0;
}

.record__title {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: center;
  margin: 0;
  font-size: var(--font-size-sm);
  font-weight: 700;
  color: var(--color-text-primary);
}

.record__meta {
  margin: 2px 0 0;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  overflow-wrap: anywhere;
}

.record__confirm {
  margin-top: var(--spacing-sm);
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  background: var(--color-background-alt);
}

.record__confirm-text {
  margin: 0 0 var(--spacing-sm);
  font-size: var(--font-size-sm);
}

.record__confirm-actions {
  display: flex;
  gap: var(--spacing-sm);
  margin-top: var(--spacing-sm);
}
</style>
