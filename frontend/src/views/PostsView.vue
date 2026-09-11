<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import ForumLayout from '@/components/forum/ForumLayout.vue'
import PostFeed from '@/components/forum/PostFeed.vue'

const route = useRoute()
const board = computed(() => typeof route.query.board === 'string' ? route.query.board : '')
</script>

<template>
  <ForumLayout :selected="board">
    <PostFeed :board="board" />
  </ForumLayout>
</template>
