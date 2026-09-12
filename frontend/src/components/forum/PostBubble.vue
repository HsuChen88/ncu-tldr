<script setup lang="ts">
import type { Post } from '@/api/posts'
import gsap from 'gsap'
import { computed, nextTick, onMounted, onUnmounted, shallowRef, useTemplateRef } from 'vue'
import { getPosts } from '@/api/posts'
import { useAuthStore } from '@/stores/useAuthStore'
import { useLoginPromptStore } from '@/stores/useLoginPromptStore'

const authStore = useAuthStore()
const loginPrompt = useLoginPromptStore()
const posts = shallowRef<Post[]>([])
const index = shallowRef(0)
const hovered = shallowRef(false)
const focused = shallowRef(false)
const closed = shallowRef(false)
const visible = shallowRef(true)
const switching = shallowRef(false)
const loading = shallowRef(true)
const error = shallowRef(false)
const current = computed(() => posts.value[index.value])
const bubble = useTemplateRef<HTMLElement>('bubble')
const content = useTemplateRef<HTMLElement>('content')
let timer: ReturnType<typeof setInterval> | undefined
let animationContext: gsap.Context | undefined
let mounted = false
const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

function rotate() {
  if (closed.value || switching.value || hovered.value || focused.value || document.hidden || posts.value.length < 2)
    return

  if (reducedMotion() || !content.value) {
    index.value = (index.value + 1) % posts.value.length
    return
  }

  switching.value = true
  animationContext?.add(() => {
    gsap.to(content.value, {
      autoAlpha: 0,
      y: -5,
      duration: 0.2,
      ease: 'power2.in',
      onComplete: async () => {
        if (closed.value || !mounted)
          return
        index.value = (index.value + 1) % posts.value.length
        await nextTick()
        if (closed.value || !mounted)
          return
        animationContext?.add(() => {
          gsap.fromTo(content.value, { autoAlpha: 0, y: 7 }, {
            autoAlpha: 1,
            y: 0,
            duration: 0.32,
            ease: 'power2.out',
            onComplete: () => { switching.value = false },
          })
        })
      },
    })
  })
}

/**
 * 發文區整區需要登入，訪客不給 RouterLink —— 否則點下去只會被路由守衛
 * 丟到 /login，泡泡本身也被卸載。改成按鈕就地開登入提示。
 */
const linkTag = computed(() => authStore.isLoggedIn ? 'RouterLink' : 'button')

function promptWhenGuest() {
  if (!authStore.isLoggedIn)
    loginPrompt.open()
}

function closeBubble() {
  if (closed.value)
    return
  closed.value = true
  clearInterval(timer)
  if (reducedMotion() || !bubble.value) {
    visible.value = false
    return
  }
  animationContext?.add(() => {
    gsap.to(bubble.value, {
      autoAlpha: 0,
      y: 12,
      scale: 0.96,
      transformOrigin: 'left bottom',
      duration: 0.2,
      ease: 'power2.in',
      onComplete: () => { visible.value = false },
    })
  })
}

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
  mounted = true
  animationContext = gsap.context(() => {}, bubble.value ?? undefined)
  load()
  timer = setInterval(rotate, 6000)
})
onUnmounted(() => {
  mounted = false
  clearInterval(timer)
  animationContext?.revert()
})
</script>

<template>
  <aside v-if="visible" ref="bubble" class="post-bubble" aria-label="發文區文章輪播" @mouseenter="hovered = true" @mouseleave="hovered = false" @focusin="focused = true" @focusout="focused = false">
    <div class="bubble-top">
      <span class="bubble-label">聊聊中央 · 發文區</span><button type="button" class="bubble-close" aria-label="關閉發文區文章泡泡" @click="closeBubble">
        <svg aria-hidden="true" viewBox="0 0 20 20" width="16" height="16"><path d="M4 4l12 12M16 4L4 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" /></svg>
      </button>
    </div>
    <div ref="content" class="bubble-content">
      <component
        :is="linkTag"
        v-if="current"
        class="bubble-link"
        v-bind="authStore.isLoggedIn
          ? { to: { name: 'post-detail', params: { id: current.id } } }
          : { type: 'button' }"
        @click="promptWhenGuest"
      >
        <span class="bubble-board">{{ current.board }}{{ current.is_demo ? ' · 範例' : '' }}</span>
        <strong class="bubble-title">{{ current.title }}</strong>
        <span class="bubble-bottom">來看看大家在聊什麼 → <span>{{ index + 1 }} / {{ posts.length }}</span></span>
      </component>
      <p v-else-if="loading" class="bubble-state">
        正在尋找新話題…
      </p>
      <p v-else-if="error" class="bubble-state">
        文章暫時無法載入 <button type="button" @click="load">
          重試
        </button>
      </p>
      <component
        :is="linkTag"
        v-else
        class="bubble-link"
        v-bind="authStore.isLoggedIn ? { to: { name: 'posts' } } : { type: 'button' }"
        @click="promptWhenGuest"
      >
        來分享第一篇文章 →
      </component>
    </div>
  </aside>
</template>

<style scoped>
.post-bubble { position: fixed; left: max(24px, env(safe-area-inset-left)); bottom: max(28px, env(safe-area-inset-bottom)); z-index: 50; width: 290px; padding: 18px 20px; box-sizing: border-box; background: #fff; border: 1px solid #dce5da; border-radius: 20px 20px 20px 5px; box-shadow: 0 10px 36px #314a3520; animation: bubble-appear 350ms ease-out; }
.post-bubble::after { content: ''; position: absolute; left: 0; bottom: -10px; border-top: 14px solid #dce5da; border-right: 14px solid transparent; }
.bubble-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.bubble-label { font-size: 12px; font-weight: 600; color: #47694f; }
.bubble-close { display: grid; place-items: center; border: 0; border-radius: 50%; background: transparent; color: var(--color-text-secondary); cursor: pointer; padding: 6px; }
.bubble-close:hover, .bubble-close:focus-visible { background: #edf3ed; color: #365b43; }
/* 訪客時這個元素是 <button>，需要抹掉瀏覽器預設樣式才能和連結長得一樣。 */
.bubble-link { display: flex; flex-direction: column; gap: 8px; width: 100%; padding: 0; border: 0; background: transparent; font: inherit; text-align: left; color: inherit; text-decoration: none; cursor: pointer; }
.bubble-board { font-size: 11px; color: var(--color-text-muted); }
.bubble-title { font-size: 15px; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere; }
.bubble-bottom { display: flex; justify-content: space-between; font-size: 11px; color: #66826b; margin-top: 4px; }
.bubble-state { font-size: 13px; }
@keyframes bubble-appear { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }
@media (prefers-reduced-motion: reduce) { .post-bubble { animation: none; } }
@media (max-width: 640px) { .post-bubble { width: 236px; left: 12px; bottom: max(18px, env(safe-area-inset-bottom)); padding: 12px 16px; } .bubble-top { margin-bottom: 6px; } .bubble-title { font-size: 13px; -webkit-line-clamp: 1; } }
</style>
