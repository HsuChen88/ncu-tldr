<script setup lang="ts">
import type { CourseComment } from '@/types'
import { shallowRef, watch } from 'vue'
import { createPostComment, deletePostComment, getPostComments } from '@/api/postComments'
import CourseComments from '@/components/CourseComments.vue'
import { useAuthStore } from '@/stores/useAuthStore'

const props = defineProps<{ postId: number }>()
const auth = useAuthStore()
const comments = shallowRef<CourseComment[]>([])
const loading = shallowRef(false)
const error = shallowRef('')
let version = 0

async function load() {
  const current = ++version
  loading.value = true
  error.value = ''
  try {
    const rows = await getPostComments(props.postId)
    if (current === version)
      comments.value = rows
  }
  catch {
    if (current === version)
      error.value = '留言載入失敗，請重試。'
  }
  finally {
    if (current === version)
      loading.value = false
  }
}

async function create(payload: { content: string, parentId?: number }) {
  try {
    await createPostComment(props.postId, payload)
    await load()
  }
  catch {
    error.value = '留言未發布，請稍後重試。'
  }
}

async function remove(payload: { commentId: number }) {
  try {
    await deletePostComment(props.postId, payload.commentId)
    await load()
  }
  catch {
    error.value = '刪除留言失敗，請重試。'
  }
}

watch([() => props.postId, () => auth.isLoggedIn], () => {
  comments.value = []
  load()
}, { immediate: true })
</script>

<template>
  <div class="post-comments">
    <p v-if="loading" role="status" class="post-comments__state">
      正在載入留言…
    </p>
    <p v-if="error" role="alert" class="post-comments__state">
      {{ error }} <button type="button" @click="load">
        重試
      </button>
    </p>
    <CourseComments
      v-if="!loading"
      :key="postId"
      :post-id="postId"
      :comments="comments"
      :can-interact="auth.isLoggedIn"
      title="文章留言"
      placeholder="留下你的想法..."
      @submit-comment="create"
      @reply="create"
      @delete-comment="remove"
    />
    <p v-if="!auth.isLoggedIn && !loading" class="post-comments__login">
      <RouterLink :to="{ name: 'login', query: { redirect: $route.fullPath } }">
        登入
      </RouterLink>後即可留言、回覆或按讚。
    </p>
  </div>
</template>

<style scoped>
.post-comments { border-top: 1px solid #e6e9e3; padding: 20px 24px 32px; }
.post-comments__state { color: var(--color-text-secondary); padding: 12px; }
.post-comments__login { text-align: center; color: var(--color-text-secondary); font-size: 14px; padding: 0 16px 20px; }
.post-comments__login a { color: #47694f; }
.post-comments :deep(.comments) { box-shadow: none; padding: 8px; background: transparent; }
@media (max-width: 640px) { .post-comments { padding: 12px; } }
</style>
