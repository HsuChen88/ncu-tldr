<script setup lang="ts">
import type { CourseSyncHealth, CourseSyncRun, CourseSyncStage, CourseSyncStatus } from '@/api/admin'
import { computed, onMounted, ref } from 'vue'
import { listCourseSyncRuns } from '@/api/admin'

const PAGE_SIZE = 20

const STATUS_LABELS: Record<CourseSyncStatus, string> = {
  running: '執行中',
  succeeded: '已更新',
  unchanged: '無變動',
  failed: '失敗',
  rejected: '被擋下',
}

const STAGE_LABELS: Record<CourseSyncStage, string> = {
  fetch: '抓取',
  import: '匯入',
}

const runs = ref<CourseSyncRun[]>([])
const health = ref<CourseSyncHealth | null>(null)
const total = ref(0)
const page = ref(0)
const isLoading = ref(false)
const loadFailed = ref(false)

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))

const healthText = computed(() => {
  const value = health.value
  if (!value)
    return ''
  const last = value.lastSuccessAt ? formatTime(value.lastSuccessAt) : '尚無紀錄'
  return `最後成功同步：${last}`
})

const seasonText = computed(() => {
  const value = health.value
  if (!value)
    return ''
  const months = value.seasonMonths.map(m => `${m} 月`).join('、')
  return value.inSeason
    ? `目前為排程月份（${months}），每天自動同步。`
    : `目前不在排程月份（${months}），需要時請手動執行。`
})

function formatTime(value: string | null): string {
  return value ? new Date(value).toLocaleString('zh-TW', { hour12: false }) : '—'
}

function affectedText(run: CourseSyncRun): string {
  const entries = Object.entries(run.affected)
  return entries.length ? entries.map(([table, count]) => `${table} ${count}`).join('、') : '—'
}

async function load(): Promise<void> {
  isLoading.value = true
  loadFailed.value = false
  try {
    const result = await listCourseSyncRuns({ limit: PAGE_SIZE, offset: page.value * PAGE_SIZE })
    runs.value = result.items
    total.value = result.total
    health.value = result.health
  }
  catch {
    loadFailed.value = true
  }
  finally {
    isLoading.value = false
  }
}

function goToPage(next: number): void {
  page.value = next
  load()
}

onMounted(load)
</script>

<template>
  <section class="course-sync" aria-label="課程同步紀錄">
    <header class="course-sync__header">
      <div>
        <h2 class="course-sync__title">
          課程同步
        </h2>
        <p v-if="health" class="course-sync__subtitle">
          {{ healthText }}
        </p>
        <p v-if="health" class="course-sync__subtitle">
          {{ seasonText }}
        </p>
      </div>
      <button type="button" class="course-sync__refresh" :disabled="isLoading" @click="load">
        {{ isLoading ? '載入中...' : '重新整理' }}
      </button>
    </header>

    <p v-if="health?.overdue" role="alert" class="course-sync__overdue">
      已超過 {{ health.overdueAfterHours }} 小時沒有成功同步。排程可能沒有執行，請檢查主機上的 timer 與 log。
    </p>

    <p v-if="loadFailed" class="course-sync__empty">
      無法載入同步紀錄。
    </p>
    <p v-else-if="!isLoading && runs.length === 0" class="course-sync__empty">
      尚無同步紀錄。
    </p>

    <ul v-else class="course-sync__list">
      <li v-for="run in runs" :key="run.id" class="course-sync__run" :data-status="run.status">
        <div class="course-sync__row">
          <span class="course-sync__badge" :class="`course-sync__badge--${run.status}`">
            {{ STATUS_LABELS[run.status] }}
          </span>
          <span class="course-sync__meta">
            #{{ run.id }} · {{ STAGE_LABELS[run.stage] }} · {{ run.trigger === 'scheduled' ? '排程' : '手動' }}
            · {{ run.semester ?? '—' }}
          </span>
          <span class="course-sync__time">{{ formatTime(run.startedAt) }}</span>
        </div>
        <p v-if="run.status === 'succeeded'" class="course-sync__affected">
          {{ affectedText(run) }}
        </p>
        <pre v-if="run.errorMessage" class="course-sync__error">{{ run.errorMessage }}</pre>
        <p v-if="run.status === 'failed' || run.status === 'rejected'" class="course-sync__notified">
          {{ run.notifiedAt ? `已寄出通知：${formatTime(run.notifiedAt)}` : '未寄出通知' }}
        </p>
      </li>
    </ul>

    <nav v-if="pageCount > 1" class="course-sync__pager">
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
.course-sync__header {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-md);
  align-items: flex-end;
  justify-content: space-between;
  margin-bottom: var(--spacing-lg);
}

.course-sync__title {
  font-size: var(--font-size-xl);
  font-weight: 800;
  color: var(--color-text-primary);
}

.course-sync__subtitle {
  margin: var(--spacing-xs) 0 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.course-sync__refresh {
  height: 38px;
  padding: 8px 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.course-sync__overdue {
  margin-bottom: var(--spacing-md);
  padding: var(--spacing-sm) var(--spacing-md);
  border: 1px solid var(--color-error);
  border-radius: var(--radius-md);
  color: var(--color-error);
  font-size: var(--font-size-sm);
}

.course-sync__empty {
  padding: var(--spacing-lg);
  text-align: center;
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
}

.course-sync__list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
  padding: 0;
  list-style: none;
}

.course-sync__run {
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
}

.course-sync__row {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: center;
}

.course-sync__badge {
  padding: 2px 8px;
  border-radius: var(--radius-full);
  font-size: var(--font-size-xs, 12px);
  background: var(--color-background-alt);
  color: var(--color-text-secondary);
}

.course-sync__badge--succeeded {
  background: var(--color-accent-primary);
  color: white;
}

.course-sync__badge--failed,
.course-sync__badge--rejected {
  background: var(--color-error);
  color: white;
}

.course-sync__meta,
.course-sync__affected,
.course-sync__notified {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.course-sync__time {
  margin-left: auto;
  font-size: var(--font-size-xs, 12px);
  color: var(--color-text-muted);
}

.course-sync__affected,
.course-sync__notified {
  margin: var(--spacing-xs) 0 0;
}

.course-sync__error {
  margin: var(--spacing-xs) 0 0;
  padding: var(--spacing-sm);
  max-height: 160px;
  overflow: auto;
  border-radius: var(--radius-sm);
  background: var(--color-background-alt);
  font-size: var(--font-size-xs, 12px);
  white-space: pre-wrap;
  word-break: break-word;
}

.course-sync__pager {
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
  justify-content: center;
  margin-top: var(--spacing-md);
}
</style>
