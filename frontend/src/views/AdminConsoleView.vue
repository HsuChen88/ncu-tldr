<script setup lang="ts">
import type { ErrorReport, ErrorReportSource, ErrorReportStatus } from '@/api/admin'
import { computed, onMounted, ref, watch } from 'vue'
import { getErrorReportStats, listErrorReports, updateErrorReport } from '@/api/admin'
import MaintenancePanel from '@/components/admin/MaintenancePanel.vue'

const PAGE_SIZE = 25

const STATUS_LABELS: Record<ErrorReportStatus, string> = {
  new: '未處理',
  investigating: '處理中',
  resolved: '已解決',
  ignored: '略過',
}

const SOURCE_LABELS: Record<ErrorReportSource, string> = {
  user: '使用者回報',
  server: '伺服器自動記錄',
}

const STATUS_OPTIONS = Object.keys(STATUS_LABELS) as ErrorReportStatus[]
const SOURCE_OPTIONS = Object.keys(SOURCE_LABELS) as ErrorReportSource[]

const reports = ref<ErrorReport[]>([])
const total = ref(0)
const stats = ref<Record<string, number>>({})
const isLoading = ref(false)
const loadFailed = ref(false)
const page = ref(0)
const statusFilter = ref<ErrorReportStatus | ''>('')
const sourceFilter = ref<ErrorReportSource | ''>('')
const selectedId = ref<string | null>(null)
const noteDraft = ref('')
const isSaving = ref(false)

const selected = computed(() => reports.value.find(report => report.id === selectedId.value) ?? null)
const pageCount = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))
const newCount = computed(() => stats.value.new ?? 0)

function formatTime(value: string): string {
  return new Date(value).toLocaleString('zh-TW', { hour12: false })
}

async function load(): Promise<void> {
  isLoading.value = true
  loadFailed.value = false
  try {
    const [pageResult, statsResult] = await Promise.all([
      listErrorReports({
        status: statusFilter.value || undefined,
        source: sourceFilter.value || undefined,
        limit: PAGE_SIZE,
        offset: page.value * PAGE_SIZE,
      }),
      getErrorReportStats(),
    ])
    reports.value = pageResult.items
    total.value = pageResult.total
    stats.value = statsResult
    if (!reports.value.some(report => report.id === selectedId.value)) {
      selectedId.value = reports.value[0]?.id ?? null
    }
  }
  catch {
    // 5xx/網路錯誤已由全站錯誤視窗處理，這裡只呈現列表的空狀態
    loadFailed.value = true
    reports.value = []
    total.value = 0
  }
  finally {
    isLoading.value = false
  }
}

async function applyUpdate(status?: ErrorReportStatus): Promise<void> {
  const report = selected.value
  if (!report || isSaving.value)
    return

  isSaving.value = true
  try {
    const updated = await updateErrorReport(report.id, {
      status,
      adminNote: noteDraft.value,
    })
    const index = reports.value.findIndex(item => item.id === updated.id)
    if (index !== -1)
      reports.value[index] = updated
    stats.value = await getErrorReportStats()
  }
  finally {
    isSaving.value = false
  }
}

function selectReport(id: string): void {
  selectedId.value = id
}

function goToPage(next: number): void {
  page.value = Math.min(Math.max(0, next), pageCount.value - 1)
}

watch([statusFilter, sourceFilter], () => {
  page.value = 0
})

watch([statusFilter, sourceFilter, page], load)

watch(selected, (report) => {
  noteDraft.value = report?.adminNote ?? ''
})

onMounted(load)
</script>

<template>
  <div class="admin-console">
    <MaintenancePanel />
    <header class="admin-console__header">
      <div>
        <h1 class="admin-console__title">
          錯誤回報後台
        </h1>
        <p class="admin-console__subtitle">
          共 {{ total }} 筆，其中 {{ newCount }} 筆未處理
        </p>
      </div>

      <div class="admin-console__filters">
        <select v-model="statusFilter" aria-label="狀態篩選">
          <option value="">
            所有狀態
          </option>
          <option v-for="status in STATUS_OPTIONS" :key="status" :value="status">
            {{ STATUS_LABELS[status] }}
          </option>
        </select>
        <select v-model="sourceFilter" aria-label="來源篩選">
          <option value="">
            所有來源
          </option>
          <option v-for="source in SOURCE_OPTIONS" :key="source" :value="source">
            {{ SOURCE_LABELS[source] }}
          </option>
        </select>
        <button type="button" class="admin-console__refresh" :disabled="isLoading" @click="load">
          {{ isLoading ? '載入中...' : '重新整理' }}
        </button>
      </div>
    </header>

    <div class="admin-console__body">
      <section class="report-list" aria-label="錯誤回報列表">
        <p v-if="isLoading" class="report-list__empty">
          載入中...
        </p>
        <p v-else-if="loadFailed" class="report-list__empty">
          無法載入回報列表。
        </p>
        <p v-else-if="reports.length === 0" class="report-list__empty">
          目前沒有符合條件的回報。
        </p>
        <button
          v-for="report in reports"
          :key="report.id"
          type="button"
          class="report-list__item"
          :class="{ 'report-list__item--active': report.id === selectedId }"
          :title="report.message"
          @click="selectReport(report.id)"
        >
          <span class="report-list__row">
            <span class="report-list__badge" :class="`report-list__badge--${report.status}`">
              {{ STATUS_LABELS[report.status] }}
            </span>
            <span class="report-list__source">{{ SOURCE_LABELS[report.source] }}</span>
          </span>
          <span class="report-list__message">{{ report.message }}</span>
          <span class="report-list__time">{{ formatTime(report.createdAt) }}</span>
        </button>

        <nav v-if="pageCount > 1" class="report-list__pager">
          <button type="button" :disabled="page === 0" @click="goToPage(page - 1)">
            上一頁
          </button>
          <span>{{ page + 1 }} / {{ pageCount }}</span>
          <button type="button" :disabled="page >= pageCount - 1" @click="goToPage(page + 1)">
            下一頁
          </button>
        </nav>
      </section>

      <section v-if="selected" class="report-detail" aria-label="錯誤回報細節">
        <h2 class="report-detail__title">
          {{ selected.message }}
        </h2>

        <dl class="report-detail__meta">
          <dt>錯誤 ID</dt>
          <dd><code>{{ selected.errorId }}</code></dd>
          <dt>來源</dt>
          <dd>{{ SOURCE_LABELS[selected.source] }}</dd>
          <dt>發生時間</dt>
          <dd>{{ formatTime(selected.createdAt) }}</dd>
          <dt>回報者</dt>
          <dd>{{ selected.userId ?? '未登入訪客' }}</dd>
          <dt>頁面</dt>
          <dd>{{ selected.route ?? '—' }}</dd>
          <dt>API</dt>
          <dd>{{ selected.apiPath ?? '—' }}</dd>
          <dt>HTTP 狀態</dt>
          <dd>{{ selected.httpStatus ?? '—' }}</dd>
          <dt>User-Agent</dt>
          <dd class="report-detail__ua">
            {{ selected.userAgent ?? '—' }}
          </dd>
        </dl>

        <template v-if="selected.userDescription">
          <h3 class="report-detail__section">
            使用者描述
          </h3>
          <p class="report-detail__description">
            {{ selected.userDescription }}
          </p>
        </template>

        <template v-if="selected.stack">
          <h3 class="report-detail__section">
            Stack trace
          </h3>
          <pre class="report-detail__stack">{{ selected.stack }}</pre>
        </template>

        <h3 class="report-detail__section">
          處理紀錄
        </h3>
        <textarea
          v-model="noteDraft"
          class="report-detail__note"
          rows="3"
          placeholder="管理員備註"
        />
        <div class="report-detail__actions">
          <button type="button" :disabled="isSaving" @click="applyUpdate()">
            儲存備註
          </button>
          <button
            v-for="status in STATUS_OPTIONS"
            :key="status"
            type="button"
            :disabled="isSaving || selected.status === status"
            @click="applyUpdate(status)"
          >
            標為{{ STATUS_LABELS[status] }}
          </button>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.admin-console {
  margin-inline: var(--spacing-lg);
}

.admin-console__header {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-md);
  align-items: flex-end;
  justify-content: space-between;
  margin-bottom: var(--spacing-lg);
}

.admin-console__title {
  font-size: var(--font-size-xl);
  font-weight: 800;
  color: var(--color-text-primary);
}

.admin-console__subtitle {
  margin: var(--spacing-xs) 0 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.admin-console__filters {
  display: flex;
  gap: var(--spacing-sm);
}

.admin-console__filters select,
.admin-console__refresh {
  height: 38px;
  padding: 8px 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.admin-console__refresh {
  width: 96px;
}

.admin-console__body {
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: var(--spacing-lg);
  align-items: start;
}

.report-list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
  min-width: 0;
  width: min(100%, 360px);
}

.report-list__empty {
  padding: var(--spacing-lg);
  text-align: center;
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
}

.report-list__item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  height: 88px;
  overflow: hidden;
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  text-align: left;
  transition: border-color var(--transition-fast);
}

.report-list__item--active {
  border-color: var(--color-accent-primary);
}

.report-list__row {
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
}

.report-list__badge {
  padding: 2px 8px;
  border-radius: var(--radius-full);
  font-size: var(--font-size-xs, 12px);
  background: var(--color-background-alt);
  color: var(--color-text-secondary);
}

.report-list__badge--new {
  background: var(--color-accent-primary);
  color: white;
}

.report-list__source,
.report-list__time {
  font-size: var(--font-size-xs, 12px);
  color: var(--color-text-muted);
}

.report-list__message {
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.report-list__pager {
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
  justify-content: center;
  padding-top: var(--spacing-sm);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.report-list__pager button {
  width: 80px;
  height: 36px;
}

.report-detail {
  min-width: 0;
  padding: var(--spacing-lg);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-md);
}

.report-detail__title {
  font-size: var(--font-size-lg);
  font-weight: 700;
  color: var(--color-text-primary);
  overflow-wrap: anywhere;
}

.report-detail__meta {
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr);
  gap: 6px var(--spacing-md);
  margin: var(--spacing-md) 0;
  font-size: var(--font-size-sm);
}

.report-detail__meta dt {
  color: var(--color-text-muted);
}

.report-detail__meta dd {
  margin: 0;
  color: var(--color-text-primary);
  overflow-wrap: anywhere;
}

.report-detail__ua {
  font-size: var(--font-size-xs, 12px);
}

.report-detail__section {
  margin-top: var(--spacing-md);
  font-size: var(--font-size-md);
  font-weight: 700;
  color: var(--color-text-primary);
}

.report-detail__description {
  margin: var(--spacing-xs) 0 0;
  font-size: var(--font-size-sm);
  line-height: 1.8;
  color: var(--color-text-secondary);
  white-space: pre-wrap;
}

.report-detail__stack {
  margin: var(--spacing-xs) 0 0;
  padding: var(--spacing-sm);
  max-height: 320px;
  overflow: auto;
  border-radius: var(--radius-md);
  background: var(--color-background-alt);
  font-size: 12px;
  line-height: 1.6;
}

.report-detail__note {
  width: 100%;
  margin-top: var(--spacing-xs);
  padding: var(--spacing-sm);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-background-alt);
  color: var(--color-text-primary);
  font-family: inherit;
  font-size: var(--font-size-sm);
  resize: vertical;
}

.report-detail__actions {
  display: grid;
  grid-template-columns: repeat(2, 104px);
  gap: var(--spacing-sm);
  margin-top: var(--spacing-sm);
}

.report-detail__actions button {
  width: 104px;
  height: 38px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.report-detail__actions button:disabled {
  opacity: 0.5;
  cursor: default;
}

@media (max-width: 900px) {
  .admin-console__body {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
