<script setup lang="ts">
import type { CourseComment } from '@/types'
import type { ReviewSortBasis } from '@/utils/reviewSort'
import { computed, ref, watch } from 'vue'
import { DEFAULT_REVIEW_SORT, sortReviews } from '@/utils/reviewSort'
import ReviewCard from './ReviewCard.vue'

const props = defineProps<{
  visible: boolean
  reviews: CourseComment[]
  courseId: number
  canReact?: boolean
}>()

const emit = defineEmits<{
  close: []
}>()

const basisOptions: { value: ReviewSortBasis, label: string }[] = [
  { value: 'popularity', label: '熱門度' },
  { value: 'semester', label: '依開課學期' },
]

const basis = ref<ReviewSortBasis>(DEFAULT_REVIEW_SORT.basis)
const textFirst = ref(DEFAULT_REVIEW_SORT.textFirst)

const sortedReviews = computed(() =>
  sortReviews(props.reviews, { basis: basis.value, textFirst: textFirst.value }),
)

// 面板內容由 v-if 控制，元件本身不會卸載，所以關閉時要自己把排序打回預設。
watch(() => props.visible, (isVisible) => {
  if (!isVisible) {
    basis.value = DEFAULT_REVIEW_SORT.basis
    textFirst.value = DEFAULT_REVIEW_SORT.textFirst
  }
})

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape')
    emit('close')
}
</script>

<template>
  <Teleport to="body">
    <Transition name="rvp-slide">
      <div
        v-if="visible"
        class="rvp__overlay"
        aria-hidden="true"
        @click.self="emit('close')"
        @keydown="handleKeydown"
      >
        <div
          class="rvp__panel"
          role="dialog"
          aria-modal="true"
          aria-label="歷史評價"
        >
          <header class="rvp__header">
            <h3 class="rvp__title">
              歷史評價
            </h3>
            <button
              type="button"
              class="rvp__close"
              aria-label="關閉"
              @click="emit('close')"
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true"
              >
                <path d="M18 6 6 18" />
                <path d="m6 6 12 12" />
              </svg>
            </button>
          </header>

          <div v-if="reviews.length" class="rvp__sort">
            <div class="rvp__sort-row">
              <span id="rvp-basis-label" class="rvp__sort-label">排序</span>
              <div
                class="rvp__segmented"
                role="radiogroup"
                aria-labelledby="rvp-basis-label"
              >
                <button
                  v-for="option in basisOptions"
                  :key="option.value"
                  type="button"
                  role="radio"
                  class="rvp__segment"
                  :class="{ 'rvp__segment--active': basis === option.value }"
                  :aria-checked="basis === option.value"
                  @click="basis = option.value"
                >
                  {{ option.label }}
                </button>
              </div>
            </div>
            <label class="rvp__toggle">
              <input v-model="textFirst" type="checkbox" class="rvp__toggle-input">
              <span>附上文字內容優先</span>
            </label>
          </div>

          <div v-if="reviews.length" class="rvp__list">
            <ReviewCard
              v-for="review in sortedReviews"
              :key="review.id"
              :review="review"
              :course-id="courseId"
              :can-react="canReact"
            />
          </div>
          <div v-else class="rvp__empty">
            <p class="rvp__empty-text">
              尚無評價
            </p>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.rvp__overlay {
  position: fixed;
  inset: 0;
  z-index: 9000;
  background: rgba(0, 0, 0, 0.25);
  backdrop-filter: blur(2px);
  -webkit-backdrop-filter: blur(2px);
}

.rvp__panel {
  position: absolute;
  top: 0;
  right: 0;
  height: 100%;
  width: min(480px, 100%);
  background: var(--color-background, #fafafa);
  box-shadow: var(--shadow-xl);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.rvp__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--spacing-lg);
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
  flex-shrink: 0;
}

.rvp__title {
  font-size: var(--font-size-lg);
  font-weight: 700;
  color: var(--color-text-primary);
}

.rvp__close {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--spacing-xs);
  border-radius: var(--radius-full);
  color: var(--color-text-muted);
  transition: all var(--transition-fast);
}

.rvp__close:hover {
  background: var(--color-tag-bg);
  color: var(--color-text-primary);
}

.rvp__sort {
  flex-shrink: 0;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--spacing-sm);
  padding: var(--spacing-sm) var(--spacing-lg);
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
}

.rvp__sort-row {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
}

.rvp__sort-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.rvp__segmented {
  display: flex;
  gap: 2px;
  padding: 2px;
  border-radius: var(--radius-full);
  background: var(--color-tag-bg);
}

.rvp__segment {
  padding: var(--spacing-xs) var(--spacing-md);
  border-radius: var(--radius-full);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  transition: all var(--transition-fast);
}

.rvp__segment:hover {
  color: var(--color-text-primary);
}

.rvp__segment--active {
  background: var(--color-background, #fafafa);
  color: var(--color-text-primary);
  font-weight: 600;
  box-shadow: var(--shadow-sm);
}

.rvp__toggle {
  display: flex;
  align-items: center;
  gap: var(--spacing-xs);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  cursor: pointer;
}

.rvp__toggle:hover {
  color: var(--color-text-primary);
}

.rvp__toggle-input {
  cursor: pointer;
}

.rvp__list {
  flex: 1;
  overflow-y: auto;
  padding: var(--spacing-md);
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
}

.rvp__empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.rvp__empty-text {
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
}

.rvp-slide-enter-active,
.rvp-slide-leave-active {
  transition: opacity 0.3s ease;
}

.rvp-slide-enter-active .rvp__panel,
.rvp-slide-leave-active .rvp__panel {
  transition: transform 0.3s ease;
}

.rvp-slide-enter-from,
.rvp-slide-leave-to {
  opacity: 0;
}

.rvp-slide-enter-from .rvp__panel,
.rvp-slide-leave-to .rvp__panel {
  transform: translateX(100%);
}
</style>
