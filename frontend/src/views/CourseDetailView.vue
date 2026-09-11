<script setup lang="ts">
import type { SubmitReviewInput } from '@/api/reviews'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import CourseDetail from '@/components/CourseDetail.vue'
import ErrorToast from '@/components/ErrorToast.vue'
import { useCommentStore } from '@/stores/useCommentStore'
import { useCourseStore } from '@/stores/useCourseStore'
import { useReviewStore } from '@/stores/useReviewStore'

const route = useRoute()
const courseStore = useCourseStore()
const reviewStore = useReviewStore()
const commentStore = useCommentStore()

const courseId = computed(() => {
  const id = route.params.id
  return typeof id === 'string' ? Number.parseInt(id, 10) : Number(id)
})

const showError = ref(false)

const course = computed(() => courseStore.selectedCourse)
const reviews = computed(() => reviewStore.getCourseReviews(courseId.value))
const comments = computed(() => commentStore.getCourseComments(courseId.value))

async function loadData() {
  if (Number.isNaN(courseId.value))
    return
  try {
    await courseStore.fetchCourseById(courseId.value)
    await reviewStore.fetchReviews(courseId.value)
    await commentStore.fetchComments(courseId.value)
  }
  catch {
    showError.value = true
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

watch(courseId, loadData)
onMounted(loadData)
</script>

<template>
  <div class="course-detail-view">
    <div v-if="course">
      <CourseDetail
        :course="course"
        :reviews="reviews"
        :comments="comments"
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
    <ErrorToast :visible="showError" @close="showError = false" />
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
