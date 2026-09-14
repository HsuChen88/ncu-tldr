<script setup lang="ts">
import type { MyReviewsViewOptions } from '@/utils/myReviewsView'
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import ReviewCard from '@/components/ReviewCard.vue'
import { useAuthStore } from '@/stores/useAuthStore'
import { useReviewStore } from '@/stores/useReviewStore'
import {
  ALL,
  courseOptions,
  DEFAULT_MY_REVIEWS_VIEW,
  filterReviews,
  MY_REVIEW_LAYOUT_OPTIONS,
  MY_REVIEW_SORT_OPTIONS,
  parseStoredView,
  semesterOptions,
  sortMyReviews,
} from '@/utils/myReviewsView'

const STORAGE_KEY = 'ncu-tldr:my-reviews-view'

const router = useRouter()
const authStore = useAuthStore()
const reviewStore = useReviewStore()

/** localStorage 在隱私模式或被停用時會丟例外，讀不到就用預設值。 */
function readStoredView(): MyReviewsViewOptions {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return parseStoredView(raw ? JSON.parse(raw) : null)
  }
  catch {
    return { ...DEFAULT_MY_REVIEWS_VIEW }
  }
}

const view = ref<MyReviewsViewOptions>(readStoredView())

watch(view, (current) => {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(current))
  }
  catch {
    // 存不了偏好不影響本次瀏覽，靜默忽略。
  }
}, { deep: true })

onMounted(async () => {
  if (!authStore.isLoggedIn) {
    router.push({ name: 'login' })
    return
  }
  await reviewStore.fetchMyReviews()
})

const courseFilterOptions = computed(() => courseOptions(reviewStore.myReviews))
const semesterFilterOptions = computed(() => semesterOptions(reviewStore.myReviews))

// 記住的篩選值可能已不存在（評價被刪、或換了帳號），否則畫面會空白且無從得知原因。
watch(courseFilterOptions, (options) => {
  if (view.value.courseId !== ALL && !options.some(o => o.value === view.value.courseId))
    view.value.courseId = ALL
})

watch(semesterFilterOptions, (options) => {
  if (view.value.semester !== ALL && !options.some(o => o.value === view.value.semester))
    view.value.semester = ALL
})

const visibleReviews = computed(() =>
  sortMyReviews(filterReviews(reviewStore.myReviews, view.value), view.value.sort),
)

function clearFilters() {
  view.value.courseId = ALL
  view.value.semester = ALL
}

const pendingDelete = ref<{ courseId: number, reviewId: number } | null>(null)

function confirmDelete(courseId: number | undefined, reviewId: number) {
  if (courseId == null)
    return
  pendingDelete.value = { courseId, reviewId }
}

function cancelDelete() {
  pendingDelete.value = null
}

async function executeDelete() {
  if (!pendingDelete.value)
    return
  const { courseId, reviewId } = pendingDelete.value
  pendingDelete.value = null
  await reviewStore.removeReview(courseId, reviewId)
}
</script>

<template>
  <section class="my-reviews">
    <h1 class="my-reviews__title">
      我的評價
    </h1>

    <div v-if="reviewStore.isLoading" class="my-reviews__pending">
      <p class="my-reviews__pending-text">
        載入中...
      </p>
    </div>

    <div v-else-if="reviewStore.myReviews.length === 0" class="my-reviews__pending">
      <p class="my-reviews__pending-text">
        目前沒有可顯示的評價。
      </p>
    </div>

    <template v-else>
      <div class="my-reviews__toolbar">
        <label class="my-reviews__field">
          <span class="my-reviews__field-label">課程</span>
          <select v-model="view.courseId" class="my-reviews__select">
            <option :value="ALL">
              全部課程
            </option>
            <option
              v-for="option in courseFilterOptions"
              :key="option.value"
              :value="option.value"
            >
              {{ option.label }}（{{ option.count }}）
            </option>
          </select>
        </label>

        <label class="my-reviews__field">
          <span class="my-reviews__field-label">學期</span>
          <select v-model="view.semester" class="my-reviews__select">
            <option :value="ALL">
              全部學期
            </option>
            <option
              v-for="option in semesterFilterOptions"
              :key="option.value"
              :value="option.value"
            >
              {{ option.label }}（{{ option.count }}）
            </option>
          </select>
        </label>

        <label class="my-reviews__field">
          <span class="my-reviews__field-label">排序</span>
          <select v-model="view.sort" class="my-reviews__select">
            <option
              v-for="option in MY_REVIEW_SORT_OPTIONS"
              :key="option.value"
              :value="option.value"
            >
              {{ option.label }}
            </option>
          </select>
        </label>

        <div
          class="my-reviews__segmented"
          role="radiogroup"
          aria-label="排版方式"
        >
          <button
            v-for="option in MY_REVIEW_LAYOUT_OPTIONS"
            :key="option.value"
            type="button"
            role="radio"
            class="my-reviews__segment"
            :class="{ 'my-reviews__segment--active': view.layout === option.value }"
            :aria-checked="view.layout === option.value"
            @click="view.layout = option.value"
          >
            {{ option.label }}
          </button>
        </div>
      </div>

      <p class="my-reviews__count">
        共 {{ visibleReviews.length }} 則評價
      </p>

      <div v-if="visibleReviews.length === 0" class="my-reviews__pending">
        <p class="my-reviews__pending-text">
          沒有符合篩選條件的評價。
        </p>
        <button type="button" class="my-reviews__clear" @click="clearFilters">
          清除篩選
        </button>
      </div>

      <div
        v-else
        class="my-reviews__list"
        :class="`my-reviews__list--${view.layout}`"
      >
        <ReviewCard
          v-for="review in visibleReviews"
          :key="review.id"
          :review="review"
          :show-delete="review.canDelete"
          :variant="view.layout === 'compact' ? 'compact' : 'card'"
          @delete="confirmDelete(review.courseId, $event.reviewId)"
        />
      </div>
    </template>

    <ConfirmDialog
      :visible="pendingDelete !== null"
      title="你確定要刪除這則評價嗎？"
      description="保留下來也許對其他人有幫助哦！"
      confirm-label="刪除"
      :countdown="3"
      confirm-variant="danger"
      @confirm="executeDelete"
      @cancel="cancelDelete"
    />
  </section>
</template>

<style scoped>
.my-reviews {
  max-width: 960px;
  margin: 0 auto;
  padding: var(--spacing-xl);
}

.my-reviews__title {
  margin-bottom: var(--spacing-lg);
}

.my-reviews__pending {
  background: var(--color-surface);
  border-radius: var(--radius-lg);
  padding: var(--spacing-lg);
  color: var(--color-text-muted);
}

.my-reviews__clear {
  margin-top: var(--spacing-sm);
  padding: 4px 12px;
  border-radius: var(--radius-sm);
  background: var(--color-tag-bg);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  transition: var(--transition-fast);
}

.my-reviews__clear:hover {
  color: var(--color-text-primary);
}

.my-reviews__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--spacing-sm) var(--spacing-md);
  margin-bottom: var(--spacing-sm);
}

.my-reviews__field {
  display: flex;
  align-items: center;
  gap: var(--spacing-xs);
  font-size: var(--font-size-sm);
}

.my-reviews__field-label {
  color: var(--color-text-muted);
  white-space: nowrap;
}

.my-reviews__select {
  max-width: 200px;
  padding: var(--spacing-xs) var(--spacing-sm);
  border: 1px solid rgba(0, 0, 0, 0.08);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.my-reviews__segmented {
  display: flex;
  gap: 2px;
  padding: 2px;
  margin-left: auto;
  border-radius: var(--radius-full);
  background: var(--color-tag-bg);
}

.my-reviews__segment {
  padding: var(--spacing-xs) var(--spacing-md);
  border-radius: var(--radius-full);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  transition: all var(--transition-fast);
}

.my-reviews__segment:hover {
  color: var(--color-text-primary);
}

.my-reviews__segment--active {
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-weight: 600;
  box-shadow: var(--shadow-sm);
}

.my-reviews__count {
  margin-bottom: var(--spacing-md);
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.my-reviews__list {
  display: grid;
  gap: var(--spacing-md);
}

.my-reviews__list--compact {
  gap: var(--spacing-sm);
}

@media (min-width: 768px) {
  .my-reviews__list--grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    align-items: start;
  }
}

@media (max-width: 640px) {
  .my-reviews__segmented {
    margin-left: 0;
  }

  .my-reviews__field {
    flex: 1 1 100%;
  }

  .my-reviews__select {
    flex: 1;
    max-width: none;
  }
}
</style>
