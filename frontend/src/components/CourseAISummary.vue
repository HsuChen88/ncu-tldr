<script setup lang="ts">
import type { SubmitReviewInput } from '@/api/reviews'
import type { CourseSummary } from '@/types'
import { ref } from 'vue'
import { useLoginPromptStore } from '@/stores/useLoginPromptStore'
import CourseReviewForm from './CourseReviewForm.vue'
import GradingPieChart from './GradingPieChart.vue'
import LoginLockedPanel from './LoginLockedPanel.vue'

const props = withDefaults(defineProps<{
  summary: CourseSummary | undefined
  courseName?: string
  locked?: boolean
}>(), { locked: false })

const emit = defineEmits<{
  openReviews: []
  submitReview: [payload: SubmitReviewInput]
}>()

const showReviewForm = ref(false)
const loginPrompt = useLoginPromptStore()
const previewItems = [
  { emoji: '📊', label: '課程概述' },
  { emoji: '💬', label: '學生評價' },
  { emoji: '📕', label: '上課用書' },
  { emoji: '📚', label: '建議先備知識' },
  { emoji: '🕐', label: '平均每週額外投入時間' },
  { emoji: '⚠️', label: '常見雷點或注意事項' },
]

function openReviewForm() {
  if (props.locked) {
    loginPrompt.open()
    return
  }
  showReviewForm.value = true
}

// 純轉發：未評分的項目必須以 null 抵達 API，不可在這裡折成 0。
function handleSubmitReview(payload: SubmitReviewInput) {
  emit('submitReview', payload)
}
</script>

<template>
  <LoginLockedPanel v-if="locked" title="AI 統整摘要">
    <section class="ai-summary ai-summary--preview" aria-label="AI 統整摘要預覽">
      <header class="ai-summary__header">
        <h3 class="ai-summary__title">
          AI 統整摘要
        </h3>
        <span class="ai-summary__preview-link">以下統整來自評價 →</span>
        <span class="ai-summary__preview-action">撰寫評價</span>
      </header>
      <div class="ai-summary__body">
        <div class="ai-summary__text">
          <div v-for="item in previewItems" :key="item.label" class="ai-summary__item">
            <span class="ai-summary__emoji">{{ item.emoji }}</span>
            <div class="ai-summary__preview-item">
              <strong>{{ item.label }}：</strong>
              <span class="ai-summary__skeleton" />
            </div>
          </div>
        </div>
        <div class="ai-summary__chart ai-summary__chart--preview">
          <div class="ai-summary__preview-chart-title">
            配分方式
          </div>
          <div class="ai-summary__preview-chart-circle" />
          <div class="ai-summary__preview-chart-lines">
            <span v-for="index in 3" :key="index" class="ai-summary__skeleton" />
          </div>
        </div>
      </div>
    </section>
    <template #actions>
      <button class="ai-summary__reviews-btn" type="button" @click="emit('openReviews')">
        查看歷史評價 →
      </button>
      <button class="ai-summary__action-btn" type="button" @click="openReviewForm">
        撰寫評價
      </button>
    </template>
  </LoginLockedPanel>
  <section v-else-if="summary" class="ai-summary" aria-label="AI 統整摘要">
    <header class="ai-summary__header">
      <h3 class="ai-summary__title">
        AI 統整摘要
      </h3>
      <button class="ai-summary__reviews-btn" type="button" @click="emit('openReviews')">
        以下統整來自 {{ summary.reviewCount }} 則評價 →
      </button>
      <button class="ai-summary__action-btn" type="button" @click="openReviewForm">
        撰寫評價
      </button>
    </header>

    <div class="ai-summary__body">
      <!-- 左側文字資訊 -->
      <div class="ai-summary__text">
        <div class="ai-summary__item">
          <span class="ai-summary__emoji">📊</span>
          <div><strong>課程概述：</strong>{{ summary.overview }}</div>
        </div>
        <div class="ai-summary__item">
          <span class="ai-summary__emoji">👥</span>
          <div><strong>適合族群：</strong>{{ summary.targetAudience }}</div>
        </div>
        <div class="ai-summary__item">
          <span class="ai-summary__emoji">📕</span>
          <div><strong>上課用書：</strong>{{ summary.textbook }}</div>
        </div>
        <div class="ai-summary__item">
          <span class="ai-summary__emoji">📚</span>
          <div><strong>建議先備知識：</strong>{{ summary.prerequisites }}</div>
        </div>
        <div class="ai-summary__item">
          <span class="ai-summary__emoji">🕐</span>
          <div><strong>平均每週額外投入時間：</strong>{{ summary.weeklyHours }}</div>
        </div>
        <div class="ai-summary__item ai-summary__item--warn">
          <span class="ai-summary__emoji">⚠️</span>
          <div><strong>常見雷點或注意事項：</strong>{{ summary.notes }}</div>
        </div>
      </div>

      <!-- 右側圓餅圖 -->
      <div class="ai-summary__chart">
        <GradingPieChart :items="summary.gradingItems" />
      </div>
    </div>
  </section>

  <!-- 尚無評價 -->
  <section v-else class="ai-summary ai-summary--empty" aria-label="尚無評價">
    <header class="ai-summary__header">
      <h3 class="ai-summary__title">
        AI 統整摘要
      </h3>
    </header>
    <div class="ai-summary__empty-body">
      <img class="ai-summary__empty-icon" src="@/assets/Nothing_box.png" alt="尚無評價">
      <div class="ai-summary__empty-content">
        <h4 class="ai-summary__empty-title">
          尚無評價
        </h4>
        <p class="ai-summary__empty-text">
          成為第一個留下修課經驗的人，評價通過審核後可額外獲得積分！
        </p>
        <button class="ai-summary__empty-btn" type="button" @click="openReviewForm">
          撰寫評價
        </button>
      </div>
    </div>
  </section>

  <CourseReviewForm
    v-if="!locked && showReviewForm"
    :course-name="courseName ?? ''"
    @close="showReviewForm = false"
    @submit="handleSubmitReview"
  />
</template>

<style scoped>
.ai-summary {
  padding: var(--spacing-lg) var(--spacing-xl);
  border-radius: var(--radius-xl);
  background:
    radial-gradient(circle at 10% 90%, rgba(203, 239, 242, 0.3), transparent 40%),
    radial-gradient(circle at 90% 10%, rgba(229, 238, 255, 0.35), transparent 35%),
    rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  box-shadow: var(--shadow-md);
}

.ai-summary__header {
  text-align: center;
  margin-bottom: var(--spacing-lg);
}

.ai-summary__title {
  font-size: var(--font-size-xl);
  font-weight: 800;
  color: var(--color-text-primary);
}

.ai-summary__reviews-btn {
  margin-top: 4px;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  background: none;
  border: none;
  cursor: pointer;
  padding: 2px 6px;
  border-radius: var(--radius-sm);
  transition: all var(--transition-fast);
}

.ai-summary__reviews-btn:hover {
  color: var(--color-accent-primary);
  background: rgba(127, 169, 184, 0.1);
  text-decoration: underline;
}

.ai-summary__action-btn {
  margin-top: var(--spacing-sm);
  padding: var(--spacing-xs) var(--spacing-md);
  border-radius: var(--radius-full);
  background: var(--color-accent-primary);
  color: white;
  font-size: var(--font-size-xs);
  font-weight: 600;
  transition: all var(--transition-fast);
}

.ai-summary__action-btn:hover {
  background: var(--color-text-primary);
}

.ai-summary__body {
  display: flex;
  gap: var(--spacing-xl);
}

.ai-summary__text {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
}

.ai-summary__item {
  display: flex;
  gap: var(--spacing-sm);
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
  line-height: 1.65;
}

.ai-summary__emoji {
  flex-shrink: 0;
  font-size: var(--font-size-base);
}

.ai-summary__chart {
  flex-shrink: 0;
  display: flex;
  align-items: flex-start;
}

.ai-summary__preview-link {
  display: block;
  margin-top: 4px;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.ai-summary__preview-action {
  display: inline-block;
  margin-top: var(--spacing-sm);
  padding: var(--spacing-xs) var(--spacing-md);
  border-radius: var(--radius-full);
  background: var(--color-accent-primary);
  color: white;
  font-size: var(--font-size-xs);
}

.ai-summary__preview-item {
  flex: 1;
}

.ai-summary__skeleton {
  display: inline-block;
  width: min(100%, 240px);
  height: 0.8em;
  border-radius: var(--radius-sm);
  background: var(--color-text-muted);
  opacity: 0.45;
}

.ai-summary__chart--preview {
  width: 160px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--spacing-sm);
}

.ai-summary__preview-chart-title {
  font-weight: 700;
}

.ai-summary__preview-chart-circle {
  width: 140px;
  height: 140px;
  border-radius: 50%;
  background: conic-gradient(#7fa9b8 0 35%, #a8c5b5 35% 65%, #8ec8c8 65% 100%);
  -webkit-mask: radial-gradient(circle, transparent 0 47px, black 48px);
  mask: radial-gradient(circle, transparent 0 47px, black 48px);
}

.ai-summary__preview-chart-lines {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
  align-items: center;
}

.ai-summary__preview-chart-lines .ai-summary__skeleton {
  width: 95px;
}

/* Empty state */
.ai-summary--empty {
  text-align: center;
}

.ai-summary__empty-body {
  display: flex;
  align-items: center;
  gap: var(--spacing-xl);
  justify-content: center;
  padding: var(--spacing-lg) 0;
}

.ai-summary__empty-icon {
  width: 120px;
  height: auto;
  flex-shrink: 0;
  object-fit: contain;
}

.ai-summary__empty-content {
  text-align: left;
}

.ai-summary__empty-title {
  font-size: var(--font-size-lg);
  font-weight: 700;
  color: var(--color-text-primary);
  margin-bottom: 4px;
}

.ai-summary__empty-text {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  margin-bottom: var(--spacing-md);
}

.ai-summary__empty-btn {
  padding: var(--spacing-sm) var(--spacing-lg);
  border-radius: var(--radius-full);
  background: var(--color-accent-primary);
  color: white;
  font-weight: 600;
  font-size: var(--font-size-sm);
  transition: all var(--transition-fast);
}

.ai-summary__empty-btn:hover {
  background: var(--color-text-primary);
  transform: translateY(-1px);
  box-shadow: var(--shadow-md);
}

@media (max-width: 700px) {
  .ai-summary__body {
    flex-direction: column;
  }

  .ai-summary__chart {
    align-self: center;
  }

  .ai-summary__empty-body {
    flex-direction: column;
    text-align: center;
  }

  .ai-summary__empty-content {
    text-align: center;
  }
}
</style>
