<script setup lang="ts">
import { onMounted, reactive, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { createPost, getBoards } from '@/api/posts'

const router = useRouter()
const boards = shallowRef<string[]>([])
const draft = reactive({ board: '', title: '', content: '' })
const busy = shallowRef(false)
const error = shallowRef('')
async function loadBoards() {
  error.value = ''
  try {
    boards.value = await getBoards()
    draft.board = boards.value[0] ?? ''
  }
  catch { error.value = '看板載入失敗，請重試。' }
}
onMounted(loadBoards)
async function submit() {
  if (busy.value)
    return
  if (!draft.title.trim() || !draft.content.trim()) {
    error.value = '請填寫標題與內容。'
    return
  }
  busy.value = true
  error.value = ''
  try {
    const post = await createPost({ board: draft.board, title: draft.title.trim(), content: draft.content.trim() })
    await router.push({ name: 'post-detail', params: { id: post.id } })
  }
  catch { error.value = '發文未完成，內容已保留在表單中，請稍後重試。' }
  finally { busy.value = false }
}
</script>

<template>
  <form class="post-form" @submit.prevent="submit">
    <RouterLink :to="{ name: 'posts' }" class="form-back">
      ← 返回發文區
    </RouterLink>
    <h1>發表文章</h1>
    <p class="form-hint">
      分享你的經驗，也讓討論保有善意。
    </p>
    <fieldset :disabled="busy" class="form-fields">
      <label class="form-label">看板<select v-model="draft.board" required><option disabled value="">選擇看板</option><option v-for="board in boards" :key="board">{{ board }}</option></select></label>
      <label class="form-label">標題<input v-model="draft.title" required maxlength="120" placeholder="用一句話介紹你的分享"></label>
      <label class="form-label">內容<textarea v-model="draft.content" required maxlength="10000" rows="12" placeholder="想和大家聊聊什麼？" /></label>
    </fieldset>
    <p class="form-count">
      {{ draft.content.length }} / 10,000
    </p>
    <p v-if="error" role="alert">
      {{ error }} <button v-if="!boards.length" type="button" @click="loadBoards">
        重新載入
      </button>
    </p>
    <button class="form-submit" type="submit" :disabled="busy || !boards.length">
      {{ busy ? '正在發表…' : '發表文章' }}
    </button>
  </form>
</template>

<style scoped>
.post-form { padding: 30px; }
.form-back { color: #47694f; text-decoration: none; font-size: 13px; }
.form-hint, .form-count { color: var(--color-text-muted); font-size: 13px; }
.form-fields { border: 0; padding: 0; margin: 24px 0 0; min-width: 0; }
.form-label { display: flex; flex-direction: column; gap: 10px; margin-bottom: 20px; font-size: 14px; }
.form-label input, .form-label select, .form-label textarea { width: 100%; box-sizing: border-box; border: 1px solid #dce2da; border-radius: 10px; padding: 12px; font: inherit; background: #fafcf9; color: inherit; }
.form-label textarea { resize: vertical; line-height: 1.8; }
.form-count { text-align: right; }
.form-submit { padding: 12px 24px; border: 0; border-radius: 24px; background: #47694f; color: white; cursor: pointer; }
.form-submit:disabled { opacity: 0.5; cursor: wait; }
</style>
