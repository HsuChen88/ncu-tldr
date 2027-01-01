<script setup lang="ts">
import type { CreditSuggestionStatus, ReviewStatus } from '@/api/adminModeration'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CourseSyncPanel from '@/components/admin/CourseSyncPanel.vue'
import CreditScorePanel from '@/components/admin/CreditScorePanel.vue'
import CreditSuggestionsPanel from '@/components/admin/CreditSuggestionsPanel.vue'
import ErrorReportsPanel from '@/components/admin/ErrorReportsPanel.vue'
import MaintenancePanel from '@/components/admin/MaintenancePanel.vue'
import ModerationOverviewPanel from '@/components/admin/ModerationOverviewPanel.vue'
import PointsLedgerPanel from '@/components/admin/PointsLedgerPanel.vue'
import ReviewModerationPanel from '@/components/admin/ReviewModerationPanel.vue'

const TABS = [
  { id: 'overview', label: '總覽' },
  { id: 'reviews', label: '評論審查' },
  { id: 'credits', label: '扣分建議' },
  { id: 'scores', label: '信用分數' },
  { id: 'points', label: '積分帳本' },
  { id: 'errors', label: '錯誤回報' },
  { id: 'course-sync', label: '課程同步' },
  { id: 'maintenance', label: '維護模式' },
] as const

type TabId = (typeof TABS)[number]['id']

const REVIEW_STATUSES: ReviewStatus[] = ['needs_review', 'collapsed', 'pending', 'accepted', 'not_required']
const CREDIT_STATUSES: CreditSuggestionStatus[] = ['suggested', 'confirmed', 'rejected', 'revoked']

const route = useRoute()
const router = useRouter()
const tabButtons = ref<HTMLButtonElement[]>([])

function queryString(value: unknown): string | undefined {
  const first = Array.isArray(value) ? value[0] : value
  return typeof first === 'string' ? first : undefined
}

const activeTab = computed<TabId>(() => {
  const requested = queryString(route.query.tab)
  return TABS.find(tab => tab.id === requested)?.id ?? 'overview'
})

const reviewStatus = computed<ReviewStatus>(() => {
  const requested = queryString(route.query.status) as ReviewStatus | undefined
  return requested && REVIEW_STATUSES.includes(requested) ? requested : 'needs_review'
})

const creditStatus = computed<CreditSuggestionStatus>(() => {
  const requested = queryString(route.query.status) as CreditSuggestionStatus | undefined
  return requested && CREDIT_STATUSES.includes(requested) ? requested : 'suggested'
})

const selectedUser = computed(() => queryString(route.query.user))

function goTo(tab: TabId, status?: string, user?: string): void {
  const query: Record<string, string> = {}
  if (tab !== 'overview')
    query.tab = tab
  if (status)
    query.status = status
  if (user)
    query.user = user
  router.replace({ query })
}

function onTabKeydown(event: KeyboardEvent, index: number): void {
  const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
  if (event.key === 'Home' || event.key === 'End') {
    event.preventDefault()
    focusTab(event.key === 'Home' ? 0 : TABS.length - 1)
    return
  }
  if (step === 0)
    return
  event.preventDefault()
  focusTab((index + step + TABS.length) % TABS.length)
}

function focusTab(index: number): void {
  const tab = TABS[index]!
  goTo(tab.id)
  tabButtons.value[index]?.focus()
}

function openFromOverview(tab: 'reviews' | 'credits', status: string): void {
  goTo(tab, status)
}
</script>

<template>
  <div class="admin-console">
    <h1 class="admin-console__title">
      管理後台
    </h1>

    <div class="admin-console__tabs" role="tablist" aria-label="管理後台分頁">
      <button
        v-for="(tab, index) in TABS"
        :id="`admin-tab-${tab.id}`"
        :key="tab.id"
        :ref="(el) => { if (el) tabButtons[index] = el as HTMLButtonElement }"
        type="button"
        role="tab"
        class="admin-console__tab"
        :class="{ 'admin-console__tab--active': tab.id === activeTab }"
        :aria-selected="tab.id === activeTab"
        :aria-controls="`admin-panel-${tab.id}`"
        :tabindex="tab.id === activeTab ? 0 : -1"
        @click="goTo(tab.id)"
        @keydown="onTabKeydown($event, index)"
      >
        {{ tab.label }}
      </button>
    </div>

    <div
      :id="`admin-panel-${activeTab}`"
      class="admin-console__panel"
      role="tabpanel"
      :aria-labelledby="`admin-tab-${activeTab}`"
    >
      <ModerationOverviewPanel v-if="activeTab === 'overview'" @open="openFromOverview" />
      <ReviewModerationPanel
        v-else-if="activeTab === 'reviews'"
        :status="reviewStatus"
        @update:status="goTo('reviews', $event)"
      />
      <CreditSuggestionsPanel
        v-else-if="activeTab === 'credits'"
        :status="creditStatus"
        @update:status="goTo('credits', $event)"
        @open-user="goTo('points', undefined, $event)"
      />
      <CreditScorePanel
        v-else-if="activeTab === 'scores'"
        :user-id="selectedUser"
        @update:user-id="goTo('scores', undefined, $event)"
      />
      <PointsLedgerPanel
        v-else-if="activeTab === 'points'"
        :user-id="selectedUser"
        @update:user-id="goTo('points', undefined, $event)"
      />
      <ErrorReportsPanel v-else-if="activeTab === 'errors'" />
      <CourseSyncPanel v-else-if="activeTab === 'course-sync'" />
      <MaintenancePanel v-else />
    </div>
  </div>
</template>

<style scoped>
.admin-console {
  margin-inline: var(--spacing-lg);
}

.admin-console__title {
  margin-bottom: var(--spacing-md);
  font-size: var(--font-size-xl);
  font-weight: 800;
  color: var(--color-text-primary);
}

.admin-console__tabs {
  display: flex;
  gap: var(--spacing-xs);
  margin-bottom: var(--spacing-lg);
  overflow-x: auto;
  border-bottom: 1px solid var(--color-background-alt);
}

.admin-console__tab {
  flex: none;
  min-height: 44px;
  padding: 0 var(--spacing-md);
  border: 0;
  border-bottom: 3px solid transparent;
  background: transparent;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  white-space: nowrap;
}

.admin-console__tab--active {
  border-bottom-color: var(--color-accent-primary);
  color: var(--color-text-primary);
  font-weight: 800;
}

@media (max-width: 520px) {
  .admin-console {
    margin-inline: var(--spacing-md);
  }
}
</style>
