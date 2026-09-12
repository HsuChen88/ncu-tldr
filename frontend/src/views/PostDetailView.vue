<script setup lang="ts">
import type { Post } from '@/api/posts'
import { shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError } from '@/api/client'
import { getPost } from '@/api/posts'
import ForumLayout from '@/components/forum/ForumLayout.vue'
import PostCommentsPanel from '@/components/forum/PostCommentsPanel.vue'

const route = useRoute()
const post = shallowRef<Post | null>(null)
const loading = shallowRef(false)
const error = shallowRef('')
let version = 0
async function load() {
  const current = ++version
  post.value = null
  loading.value = true
  error.value = ''
  try {
    const result = await getPost(String(route.params.id))
    if (current === version)
      post.value = result
  }
  catch (err) {
    if (current === version)
      error.value = err instanceof ApiError && err.status === 404 ? '找不到這篇文章。' : '文章載入失敗，請重試。'
  }
  finally {
    if (current === version)
      loading.value = false
  }
}
watch(() => route.params.id, load, { immediate: true })
</script>

<template>
  <ForumLayout :selected="post?.board">
    <article class="post-detail">
      <RouterLink :to="{ name: 'posts', query: post ? { board: post.board } : {} }" class="detail-back">
        ← 返回文章列表
      </RouterLink>
      <p v-if="loading" role="status">
        正在載入文章…
      </p>
      <p v-else-if="error" role="alert">
        {{ error }} <button type="button" @click="load">
          重試
        </button>
      </p>
      <template v-else-if="post">
        <p class="detail-meta">
          {{ post.board }} · {{ post.author }}<span v-if="post.is_demo"> · 範例</span>
        </p>
        <h1 class="detail-title">
          {{ post.title }}
        </h1>
        <time class="detail-meta" :datetime="post.created_at">{{ new Date(post.created_at).toLocaleString('zh-TW') }}</time>
        <p class="detail-content">
          {{ post.content }}
        </p>
      </template>
    </article>
    <PostCommentsPanel v-if="post" :key="post.id" :post-id="post.id" />
  </ForumLayout>
</template>

<style scoped>
.post-detail { padding: 32px; min-height: 420px; }
.detail-back { color: #47694f; text-decoration: none; font-size: 13px; }
.detail-meta { color: var(--color-text-muted); font-size: 13px; margin-top: 30px; }
.detail-title { font-size: 28px; margin: 18px 0; overflow-wrap: anywhere; }
.detail-content { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 2; margin-top: 32px; }
@media (max-width: 640px) { .post-detail { padding: 24px 18px; } }
</style>
