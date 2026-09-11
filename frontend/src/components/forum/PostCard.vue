<script setup lang="ts">
import type { Post } from '@/api/posts'

defineProps<{ post: Post }>()
</script>

<template>
  <article class="post-card">
    <p class="post-meta">
      <span class="post-avatar">{{ post.board.slice(0, 1) }}</span>{{ post.board }} · {{ post.author }} <span v-if="post.is_demo" class="post-demo">範例</span>
    </p>
    <RouterLink :to="{ name: 'post-detail', params: { id: post.id } }" class="post-link">
      <h2 class="post-title">
        {{ post.title }}
      </h2>
      <p class="post-excerpt">
        {{ post.content }}
      </p>
    </RouterLink>
    <div class="post-footer">
      <time :datetime="post.created_at">{{ new Date(post.created_at).toLocaleDateString('zh-TW') }}</time><span>閱讀文章 →</span>
    </div>
  </article>
</template>

<style scoped>
.post-card { padding: 26px 30px; border-bottom: 1px solid #edf0eb; }
.post-card:hover { background: #fafcf9; }
.post-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; font-size: 12px; color: var(--color-text-secondary); }
.post-avatar { display: inline-grid; place-items: center; background: #e7eee7; color: #42634c; width: 28px; height: 28px; border-radius: 50%; }
.post-demo { font-size: 10px; padding: 2px 6px; background: #f2efe6; border-radius: 4px; }
.post-link { color: inherit; text-decoration: none; }
.post-title { font-size: 19px; margin: 14px 0 10px; overflow-wrap: anywhere; }
.post-excerpt { color: var(--color-text-secondary); font-size: 14px; line-height: 1.8; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere; }
.post-footer { display: flex; justify-content: space-between; margin-top: 18px; color: var(--color-text-muted); font-size: 12px; }
@media (max-width: 640px) { .post-card { padding: 22px 18px; } }
</style>
