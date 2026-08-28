<script setup lang="ts">
import type { WishCourse } from '@/types'
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import WishRankingList from '@/components/WishRankingList.vue'
import { useWishStore } from '@/stores/useWishStore'

const router = useRouter()
const wishStore = useWishStore()

onMounted(async () => {
  await wishStore.fetchWishlist()
})

function handleSelectCourse(course: WishCourse) {
  router.push({ name: 'course-detail', params: { id: course.courseId } })
}
</script>

<template>
  <section class="wishlist-page">
    <header class="wishlist-page__header">
      <span class="wishlist-page__eyebrow">✨ 許願池</span>
      <h1 class="wishlist-page__title">
        完整許願排行
      </h1>
      <p class="wishlist-page__description">
        看看大家最期待哪些課程，點擊課程即可查看完整資訊。
      </p>
    </header>

    <div class="wishlist-page__card">
      <p v-if="wishStore.isLoading" class="wishlist-page__status" role="status">
        排行載入中…
      </p>
      <div v-else-if="wishStore.sortedWishes.length === 0" class="wishlist-page__empty">
        <span class="wishlist-page__empty-icon" aria-hidden="true">🌱</span>
        <p class="wishlist-page__empty-title">
          還沒有任何許願
        </p>
        <p class="wishlist-page__empty-text">
          回到首頁，成為第一個向課程女神許願的人吧！
        </p>
      </div>
      <WishRankingList
        v-else
        :wishes="wishStore.sortedWishes"
        @select-course="handleSelectCourse"
      />
    </div>
  </section>
</template>

<style scoped>
.wishlist-page {
  width: min(100% - (var(--spacing-xl) * 2), 880px);
  margin: 0 auto;
}

.wishlist-page__header {
  margin-bottom: var(--spacing-xl);
  text-align: center;
}

.wishlist-page__eyebrow {
  display: inline-block;
  margin-bottom: var(--spacing-sm);
  color: var(--color-accent-primary);
  font-size: var(--font-size-sm);
  font-weight: 700;
  letter-spacing: 1px;
}

.wishlist-page__title {
  margin-bottom: var(--spacing-sm);
  color: var(--color-text-primary);
}

.wishlist-page__description {
  color: var(--color-text-secondary);
  line-height: 1.7;
}

.wishlist-page__card {
  padding: var(--spacing-xl);
  border: 1px solid rgba(255, 255, 255, 0.5);
  border-radius: var(--radius-lg);
  background: var(--wishing-well-gradient);
  box-shadow: var(--shadow-lg);
}

.wishlist-page__status,
.wishlist-page__empty {
  padding: var(--spacing-2xl) var(--spacing-md);
  color: var(--color-text-muted);
  text-align: center;
}

.wishlist-page__empty-icon {
  display: block;
  margin-bottom: var(--spacing-sm);
  font-size: 2rem;
}

.wishlist-page__empty-title {
  margin-bottom: var(--spacing-xs);
  color: var(--color-text-primary);
  font-weight: 600;
}

.wishlist-page__empty-text {
  font-size: var(--font-size-sm);
}

@media (max-width: 640px) {
  .wishlist-page {
    width: calc(100% - (var(--spacing-md) * 2));
  }

  .wishlist-page__card {
    padding: var(--spacing-md);
  }
}
</style>
