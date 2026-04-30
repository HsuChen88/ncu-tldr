<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ReviewCard from '@/components/ReviewCard.vue'
import { useAuthStore } from '@/stores/useAuthStore'
import { useReviewStore } from '@/stores/useReviewStore'

const router = useRouter()
const authStore = useAuthStore()
const reviewStore = useReviewStore()

onMounted(async () => {
  if (!authStore.isLoggedIn) {
    router.push({ name: 'login' })
    return
  }
  await reviewStore.fetchMyReviews()
})

const pendingDelete = ref<{ courseId: number, reviewId: number } | null>(null)
const deleteCountdown = ref(0)
let deleteCountdownTimer: ReturnType<typeof setInterval> | null = null

function confirmDelete(courseId: number | undefined, reviewId: number) {
  if (courseId == null)
    return
  pendingDelete.value = { courseId, reviewId }
  deleteCountdown.value = 3
  deleteCountdownTimer = setInterval(() => {
    deleteCountdown.value -= 1
    if (deleteCountdown.value <= 0) {
      clearInterval(deleteCountdownTimer!)
      deleteCountdownTimer = null
    }
  }, 1000)
}

function cancelDelete() {
  if (deleteCountdownTimer) {
    clearInterval(deleteCountdownTimer)
    deleteCountdownTimer = null
  }
  pendingDelete.value = null
  deleteCountdown.value = 0
}

async function executeDelete() {
  if (!pendingDelete.value)
    return
  const { courseId, reviewId } = pendingDelete.value
  cancelDelete()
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

    <div v-else class="my-reviews__list">
      <ReviewCard
        v-for="review in reviewStore.myReviews"
        :key="review.id"
        :review="review"
        :show-delete="review.canDelete"
        @delete="confirmDelete(review.courseId, $event.reviewId)"
      />
    </div>

    <Teleport to="body">
      <Transition name="mrv-confirm-fade">
        <div
          v-if="pendingDelete !== null"
          class="mrv-confirm-overlay"
          @click.self="cancelDelete"
        >
          <div class="mrv-confirm-dialog" role="dialog" aria-modal="true">
            <p class="mrv-confirm-text">
              你確定要刪除這則評價嗎？ 評價對其他同學很有幫助哦！
            </p>
            <div class="mrv-confirm-actions">
              <button
                type="button"
                class="mrv-confirm-delete-btn"
                :disabled="deleteCountdown > 0"
                @click="executeDelete"
              >
                {{ deleteCountdown > 0 ? `刪除（${deleteCountdown}）` : '刪除' }}
              </button>
              <button
                type="button"
                class="mrv-confirm-cancel-btn"
                @click="cancelDelete"
              >
                取消
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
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

.my-reviews__list {
  display: grid;
  gap: var(--spacing-md);
}

.mrv-confirm-overlay {
  position: fixed;
  inset: 0;
  z-index: 9500;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.4);
  backdrop-filter: blur(2px);
  -webkit-backdrop-filter: blur(2px);
}

.mrv-confirm-dialog {
  background: var(--color-surface);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-xl);
  padding: var(--spacing-xl);
  max-width: 360px;
  width: 90%;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-lg);
}

.mrv-confirm-text {
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
  line-height: 1.6;
  text-align: center;
}

.mrv-confirm-actions {
  display: flex;
  gap: var(--spacing-sm);
  justify-content: center;
}

.mrv-confirm-delete-btn {
  padding: var(--spacing-sm) var(--spacing-xl);
  border-radius: var(--radius-full);
  font-size: var(--font-size-sm);
  font-weight: 500;
  color: var(--color-text-muted);
  background: var(--color-tag-bg);
  border: 1px solid var(--color-text-muted);
  transition: all var(--transition-fast);
  min-width: 96px;
}

.mrv-confirm-delete-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.mrv-confirm-delete-btn:not(:disabled):hover {
  background: #e57373;
  border-color: #e57373;
  color: white;
}

.mrv-confirm-cancel-btn {
  padding: var(--spacing-sm) var(--spacing-xl);
  border-radius: var(--radius-full);
  font-size: var(--font-size-sm);
  font-weight: 600;
  color: white;
  background: var(--color-text-primary);
  border: 1px solid transparent;
  transition: all var(--transition-fast);
}

.mrv-confirm-cancel-btn:hover {
  opacity: 0.85;
}

.mrv-confirm-fade-enter-active,
.mrv-confirm-fade-leave-active {
  transition: opacity var(--transition-fast);
}

.mrv-confirm-fade-enter-from,
.mrv-confirm-fade-leave-to {
  opacity: 0;
}
</style>
