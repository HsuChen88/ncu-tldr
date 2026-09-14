<script setup lang="ts">
import type { Post } from '@/api/posts'
import { shallowRef, watch } from 'vue'
import { getPosts } from '@/api/posts'
import PostCard from './PostCard.vue'

const props = defineProps<{ board: string, keyword?: string }>()
const posts = shallowRef<Post[]>([])
const page = shallowRef(0)
const loading = shallowRef(false)
const error = shallowRef(false)
let version = 0
async function load() {
  const current = ++version
  loading.value = true
  error.value = false
  try {
    const result = await getPosts(props.board, page.value * 20, 21, props.keyword ?? '')
    if (current === version)
      posts.value = result
  }
  catch {
    if (current === version)
      error.value = true
  }
  finally {
    if (current === version)
      loading.value = false
  }
}
watch(() => [props.board, props.keyword], () => {
  page.value = 0
  load()
}, { immediate: true })
function changePage(delta: number) {
  page.value += delta
  load()
}
</script>

<template>
  <header class="feed-header">
    <div>
      <p class="feed-kicker">
        聊聊你的中央日常
      </p><h1 class="feed-title">
        {{ board || '發文區' }}
      </h1>
    </div>
    <RouterLink :to="{ name: 'post-new' }" class="feed-compose">
      ＋ 發表文章
    </RouterLink>
  </header>
  <div class="feed-tab">
    {{ keyword ? `「${keyword}」的搜尋結果` : '最新文章' }}
  </div>
  <p v-if="loading" class="feed-state" role="status">
    正在載入文章…
  </p>
  <div v-else-if="error" class="feed-state" role="alert">
    無法載入文章。<button type="button" @click="load">
      重試
    </button>
  </div>
  <template v-else>
    <PostCard v-for="post in posts.slice(0, 20)" :key="post.id" :post="post" />
    <p v-if="!posts.length" class="feed-state">
      {{ keyword ? '找不到符合的文章，換個關鍵字試試。' : '還沒有文章，來分享第一篇吧。' }}
    </p>
    <nav v-if="page > 0 || posts.length > 20" class="feed-pagination" aria-label="文章分頁">
      <button type="button" :disabled="page === 0" @click="changePage(-1)">
        上一頁
      </button><span>第 {{ page + 1 }} 頁</span><button type="button" :disabled="posts.length <= 20" @click="changePage(1)">
        下一頁
      </button>
    </nav>
  </template>
</template>

<style scoped>
.feed-header { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 30px; }
.feed-kicker { color: var(--color-text-muted); font-size: 12px; margin-bottom: 8px; }
.feed-title { font-size: 26px; margin: 0; }
.feed-compose { background: #47694f; color: white; padding: 11px 16px; border-radius: 24px; text-decoration: none; font-size: 13px; white-space: nowrap; }
.feed-tab { padding: 16px 30px; color: #47694f; font-weight: 600; font-size: 14px; border-bottom: 2px solid #dce5dc; }
.feed-state { text-align: center; padding: 60px 20px; color: var(--color-text-secondary); }
.feed-pagination { display: flex; justify-content: center; align-items: center; gap: 20px; padding: 24px; }
@media (max-width: 640px) { .feed-header { padding: 24px 18px; } }
</style>
