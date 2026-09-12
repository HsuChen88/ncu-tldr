<script setup lang="ts">
import type { Post } from '@/api/posts'
import { computed, onMounted, onUnmounted, shallowRef } from 'vue'
import { getPosts } from '@/api/posts'
import { useAuthStore } from '@/stores/useAuthStore'
import { useLoginPromptStore } from '@/stores/useLoginPromptStore'

const posts = shallowRef<Post[]>([])
const index = shallowRef(0)
const hovered = shallowRef(false)
const focused = shallowRef(false)
const paused = shallowRef(false)
const loading = shallowRef(true)
const error = shallowRef(false)
const current = computed(() => posts.value[index.value])
const authStore = useAuthStore()
const loginPrompt = useLoginPromptStore()
let timer: ReturnType<typeof setInterval> | undefined
async function load() {
  loading.value = true
  error.value = false
  try {
    posts.value = await getPosts('', 0, 10)
    index.value = 0
  }
  catch { error.value = true }
  finally { loading.value = false }
}
onMounted(() => {
  load()
  timer = setInterval(() => {
    if (!hovered.value && !focused.value && !paused.value && !document.hidden && posts.value.length > 1)
      index.value = (index.value + 1) % posts.value.length
  }, 6000)
})
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <aside class="post-bubble" aria-label="發文區文章輪播" @mouseenter="hovered = true" @mouseleave="hovered = false" @focusin="focused = true" @focusout="focused = false">
    <div class="bubble-top">
      <span class="bubble-label">聊聊中央 · 發文區</span><button v-if="posts.length > 1" type="button" class="bubble-pause" :aria-label="paused ? '播放文章輪播' : '暫停文章輪播'" @click="paused = !paused">
        {{ paused ? '播放' : '暫停' }}
      </button>
    </div>
    <button v-if="current && !authStore.isLoggedIn" type="button" class="bubble-link" @click="loginPrompt.open">
      <span class="bubble-board">{{ current.board }}{{ current.is_demo ? ' · 範例' : '' }}</span>
      <strong class="bubble-title">{{ current.title }}</strong>
      <span class="bubble-bottom">來看看大家在聊什麼 → <span>{{ index + 1 }} / {{ posts.length }}</span></span>
    </button>
    <RouterLink v-else-if="current" :to="{ name: 'post-detail', params: { id: current.id } }" class="bubble-link">
      <span class="bubble-board">{{ current.board }}{{ current.is_demo ? ' · 範例' : '' }}</span>
      <strong class="bubble-title">{{ current.title }}</strong>
      <span class="bubble-bottom">來看看大家在聊什麼 → <span>{{ index + 1 }} / {{ posts.length }}</span></span>
    </RouterLink>
    <p v-else-if="loading" class="bubble-state">
      正在尋找新話題…
    </p>
    <p v-else-if="error" class="bubble-state">
      文章暫時無法載入 <button type="button" @click="load">
        重試
      </button>
    </p>
    <button v-else-if="!authStore.isLoggedIn" type="button" class="bubble-link" @click="loginPrompt.open">
      來分享第一篇文章 →
    </button>
    <RouterLink v-else :to="{ name: 'posts' }" class="bubble-link">
      來分享第一篇文章 →
    </RouterLink>
  </aside>
</template>

<style scoped>
.post-bubble { position: fixed; left: max(24px, env(safe-area-inset-left)); bottom: max(28px, env(safe-area-inset-bottom)); z-index: 50; width: 290px; padding: 18px 20px; box-sizing: border-box; background: #fff; border: 1px solid #dce5da; border-radius: 20px 20px 20px 5px; box-shadow: 0 10px 36px #314a3520; animation: bubble-appear 350ms ease-out; }
.post-bubble::after { content: ''; position: absolute; left: 0; bottom: -10px; border-top: 14px solid #dce5da; border-right: 14px solid transparent; }
.bubble-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.bubble-label { font-size: 12px; font-weight: 600; color: #47694f; }
.bubble-pause { border: 0; background: transparent; color: var(--color-text-secondary); font-size: 11px; cursor: pointer; padding: 5px; }
.bubble-link { display: flex; width: 100%; flex-direction: column; gap: 8px; padding: 0; border: 0; background: transparent; color: inherit; text-decoration: none; text-align: left; cursor: pointer; }
.bubble-board { font-size: 11px; color: var(--color-text-muted); }
.bubble-title { font-size: 15px; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere; }
.bubble-bottom { display: flex; justify-content: space-between; font-size: 11px; color: #66826b; margin-top: 4px; }
.bubble-state { font-size: 13px; }
@keyframes bubble-appear { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }
@media (prefers-reduced-motion: reduce) { .post-bubble { animation: none; } }
@media (max-width: 640px) { .post-bubble { width: 236px; left: 12px; bottom: max(18px, env(safe-area-inset-bottom)); padding: 12px 16px; } .bubble-top { margin-bottom: 6px; } .bubble-title { font-size: 13px; -webkit-line-clamp: 1; } }
</style>
