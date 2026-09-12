<script setup lang="ts">
import type { SubmitReviewInput } from '@/api/reviews'
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import CourseDetail from '@/components/CourseDetail.vue'
import { useAuthStore } from '@/stores/useAuthStore'
import { useCommentStore } from '@/stores/useCommentStore'
import { useCourseStore } from '@/stores/useCourseStore'
import { useErrorStore } from '@/stores/useErrorStore'
import { useReviewStore } from '@/stores/useReviewStore'

const route = useRoute()
const courseStore = useCourseStore()
const reviewStore = useReviewStore()
const commentStore = useCommentStore()
const authStore = useAuthStore()
const errorStore = useErrorStore()

const courseId = computed(() => {
  const id = route.params.id
  return typeof id === 'string' ? Number.parseInt(id, 10) : Number(id)
})

const course = computed(() => courseStore.selectedCourse)
const reviews = computed(() => reviewStore.getCourseReviews(courseId.value))
const comments = computed(() => commentStore.getCourseComments(courseId.value))

/**
 * 每次載入自己的序號。離開課程頁時 `courseId` 會變成 NaN，
 * 若中途重讀 `courseId.value` 就會對 `/courses/NaN/reviews` 發請求（422），
 * 因此 id 只在進入時取一次，並用序號作廢掉被取代的載入。
 */
let loadToken = 0

async function loadData() {
  const token = ++loadToken
  const id = courseId.value
  if (Number.isNaN(id))
    return
  try {
    await courseStore.fetchCourseById(id)
    if (token !== loadToken)
      return
    await reviewStore.fetchReviews(id)
    if (token !== loadToken)
      return
    if (authStore.isLoggedIn)
      await commentStore.fetchComments(id)
  }
  catch (err) {
    if (token === loadToken)
      errorStore.captureException(err)
  }
}

async function handleReply(payload: { parentId: number, content: string }) {
  if (Number.isNaN(courseId.value))
    return
  await commentStore.addReply(courseId.value, {
    content: payload.content,
    parentId: payload.parentId,
  })
}

async function handleDeleteComment(payload: { commentId: number }) {
  if (Number.isNaN(courseId.value))
    return
  await commentStore.removeComment(courseId.value, payload.commentId)
}

async function handleSubmitComment(payload: { content: string }) {
  if (Number.isNaN(courseId.value))
    return
  await commentStore.addReply(courseId.value, { content: payload.content })
}

async function handleSubmitReview(payload: SubmitReviewInput) {
  if (!courseStore.selectedCourse)
    return

  await reviewStore.submitReview(courseId.value, payload)

  // 課程平均由 PostgreSQL AVG 計算，且每個 nullable 評分欄位的樣本數不同。
  // 送出成功後重新取得 server aggregate，避免前端維護另一套不完整的統計邏輯。
  await courseStore.fetchCourseById(courseId.value)
}

watch([courseId, () => authStore.isLoggedIn], loadData, { immediate: true })
</script>

<template>
  <div class="course-detail-view">
    <div v-if="course">
      <CourseDetail
        :course="course"
        :reviews="reviews"
        :comments="comments"
        :is-logged-in="authStore.isLoggedIn"
        @reply="handleReply"
        @delete-comment="handleDeleteComment"
        @submit-review="handleSubmitReview"
        @submit-comment="handleSubmitComment"
      />
    </div>
    <div v-else class="not-found">
      <p>
        找不到該課程資訊。
      </p>
    </div>
  </div>
</template>

<style scoped>
.course-detail-view {
  width: 100%;
}

.not-found {
  text-align: center;
  padding: 4rem;
  color: var(--color-text-muted);
  font-size: 1.2rem;
}
</style>
