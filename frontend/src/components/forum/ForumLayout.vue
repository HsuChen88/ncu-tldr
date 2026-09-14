<script setup lang="ts">
import { onMounted, shallowRef } from 'vue'
import { getBoards } from '@/api/posts'

defineProps<{ selected?: string }>()
const boards = shallowRef<string[]>([])
const error = shallowRef(false)
async function load() {
  error.value = false
  try {
    boards.value = await getBoards()
  }
  catch { error.value = true }
}
onMounted(load)
</script>

<template>
  <div v-if="$slots.search" class="forum-search">
    <slot name="search" />
  </div>
  <div class="forum-layout">
    <aside class="forum-sidebar">
      <p class="forum-eyebrow">
        NCU COMMUNITY
      </p>
      <h2 class="forum-heading">
        看板列表
      </h2>
      <nav class="forum-boards" aria-label="看板列表">
        <RouterLink :to="{ name: 'posts' }" class="forum-board" :class="{ selected: !selected }">
          全部文章
        </RouterLink>
        <RouterLink v-for="board in boards" :key="board" :to="{ name: 'posts', query: { board } }" class="forum-board" :class="{ selected: selected === board }">
          # {{ board }}
        </RouterLink>
      </nav>
      <button v-if="error" type="button" @click="load">
        重新載入看板
      </button>
      <p class="forum-note">
        課堂內外，都有值得分享的事。
      </p>
    </aside>
    <section class="forum-panel">
      <slot />
    </section>
    <div class="forum-reserved" aria-hidden="true" />
  </div>
</template>

<style scoped>
.forum-search { display: flex; justify-content: center; max-width: 1240px; margin: 24px auto 0; padding: 0 24px; --color-accent-primary: #47694f; --color-accent-secondary: #365b43; --search-bar-focus-ring: rgba(71, 105, 79, 0.16); }
.forum-layout { display: grid; grid-template-columns: 200px minmax(0, 720px) minmax(0, 220px); gap: 28px; max-width: 1240px; margin: 16px auto; padding: 0 24px; align-items: start; }
.forum-sidebar { position: sticky; top: 110px; }
.forum-eyebrow { font-size: 11px; letter-spacing: 2px; color: var(--color-text-muted); }
.forum-heading { margin: 16px 0; font-size: 18px; }
.forum-boards { display: flex; flex-direction: column; gap: 6px; }
.forum-board { padding: 13px 16px; border-radius: 12px; color: var(--color-text-secondary); text-decoration: none; white-space: nowrap; }
.forum-board:hover, .forum-board.selected { background: #e7eee7; color: #365b43; }
.forum-note { margin-top: 28px; font-size: 12px; line-height: 1.8; color: var(--color-text-muted); }
.forum-panel { min-width: 0; background: #fff; border: 1px solid #e6e9e3; border-radius: 20px; overflow: hidden; }
@media (max-width: 1100px) { .forum-layout { grid-template-columns: 180px minmax(0, 1fr); } .forum-reserved { display: none; } }
@media (max-width: 640px) { .forum-search { margin-top: 12px; padding: 0 12px; } .forum-layout { display: block; padding: 0 12px; margin-top: 0; } .forum-sidebar { z-index: 5; top: 68px; background: var(--color-background, #f8f9f6); padding: 8px 0; } .forum-eyebrow, .forum-heading, .forum-note { display: none; } .forum-boards { flex-direction: row; overflow-x: auto; } .forum-board { padding: 10px 12px; } .forum-panel { margin-top: 12px; } }
</style>
