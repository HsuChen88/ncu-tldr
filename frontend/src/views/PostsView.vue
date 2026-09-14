<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ForumLayout from '@/components/forum/ForumLayout.vue'
import PostFeed from '@/components/forum/PostFeed.vue'
import SearchBar from '@/components/SearchBar.vue'

const route = useRoute()
const router = useRouter()
const board = computed(() => typeof route.query.board === 'string' ? route.query.board : '')
const keyword = computed(() => typeof route.query.q === 'string' ? route.query.q : '')

function handleSearch(query: string) {
  router.replace({ name: 'posts', query: { ...(board.value && { board: board.value }), ...(query && { q: query }) } })
}
</script>

<template>
  <ForumLayout :selected="board">
    <template #search>
      <SearchBar :initial-query="keyword" placeholder="搜尋文章標題、內容..." @search="handleSearch" />
    </template>
    <PostFeed :board="board" :keyword="keyword" />
  </ForumLayout>
</template>
