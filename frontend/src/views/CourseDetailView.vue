<script setup lang="ts">
import type { SubmitReviewInput } from '@/api/reviews'
import type { CourseRatings } from '@/types'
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
  const selected = courseStore.selectedCourse
  if (payload.ratings) {
    const reviewCount = selected.summary?.reviewCount ?? 0
    const submitted = payload.ratings

    // 樂觀更新：只把「這次真的有評分」的項目併入平均。
    // 未評分項目維持原平均，否則 null 會被當成 0 拉低分數。
    const foldRating = (field: keyof CourseRatings): number => {
      const current = selected.ratings?.[field] ?? 0
      const value = submitted[field]
      if (value === null)
        return current
      return Number((((current * reviewCount) + value) / (reviewCount + 1)).toFixed(2))
    }

    courseStore.applyReviewRatings(courseId.value, {
      gain: foldRating('gain'),
      highScore: foldRating('highScore'),
      easiness: foldRating('easiness'),
      teacherStyle: foldRating('teacherStyle'),
    })
  }
  await reviewStore.submitReview(courseId.value, {
    semester: payload.semester,
    title: payload.title,
    content: payload.content,
    ratings: payload.ratings,
    weeklyHours: payload.weeklyHours,
    textbook: payload.textbook,
  })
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
