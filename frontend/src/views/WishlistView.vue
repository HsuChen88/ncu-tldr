<script setup lang="ts">
import type { WishCourse } from '@/types'
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import WishingWellWishButton from '@/components/WishingWellWishButton.vue'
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
    <!-- 裝飾性背景卡片，延續首頁許願池的堆疊效果 -->
    <div class="wishlist-page__bg-card wishlist-page__bg-card--1" />
    <div class="wishlist-page__bg-card wishlist-page__bg-card--2" />

    <div class="wishlist-page__card">
      <header class="wishlist-page__header">
        <span class="wishlist-page__icon" aria-hidden="true">✨</span>
        <div class="wishlist-page__heading">
          <h1 class="wishlist-page__title">
            許願池完整排行
          </h1>
          <p class="wishlist-page__description">
            看看大家最期待哪些課程，點擊課程即可查看完整資訊。
          </p>
        </div>
      </header>

      <div class="wishlist-page__body">
        <div class="wishlist-page__ranking">
          <p v-if="wishStore.isLoading" class="wishlist-page__status" role="status">
            排行載入中…
          </p>
          <div v-else-if="wishStore.sortedWishes.length === 0" class="wishlist-page__empty">
            <span class="wishlist-page__empty-icon" aria-hidden="true">🌱</span>
            <p class="wishlist-page__empty-title">
              還沒有任何許願
            </p>
            <p class="wishlist-page__empty-text">
              點擊許願池，成為第一個向課程女神許願的人吧！
            </p>
          </div>
          <WishRankingList
            v-else
            :wishes="wishStore.sortedWishes"
            @select-course="handleSelectCourse"
          />
        </div>

        <aside class="wishlist-page__aside">
          <WishingWellWishButton />
          <p class="wishlist-page__aside-text">
            沒看到想上的課？向課程女神許個願。
          </p>
        </aside>
      </div>
    </div>
  </section>
</template>

<style scoped>
.wishlist-page {
  position: relative;
  width: min(100% - (var(--spacing-xl) * 2), 960px);
  margin: 0 auto;
}

/* 裝飾性背景卡片 - 堆疊效果（角度比首頁小，避免高卡片邊角偏移過多） */
.wishlist-page__bg-card {
  position: absolute;
  inset: 0;
  border-radius: var(--radius-lg);
  background: linear-gradient(135deg, var(--color-accent-teal) 0%, var(--color-accent-secondary) 100%);
  opacity: 0.6;
}

.wishlist-page__bg-card--1 {
  transform: rotate(-1.2deg) translateX(-10px);
}

.wishlist-page__bg-card--2 {
  transform: rotate(-0.6deg) translateX(-5px);
  opacity: 0.8;
}

.wishlist-page__card {
  position: relative;
  padding: var(--spacing-xl);
  border: 1px solid rgba(255, 255, 255, 0.5);
  border-radius: var(--radius-lg);
  background: var(--wishing-well-gradient);
  box-shadow: var(--shadow-lg);
}

.wishlist-page__header {
  display: flex;
  align-items: flex-start;
  gap: var(--spacing-md);
  margin-bottom: var(--spacing-lg);
  padding-bottom: var(--spacing-md);
  border-bottom: 1px solid rgba(127, 169, 184, 0.2);
}

.wishlist-page__icon {
  font-size: var(--font-size-xl);
  line-height: 1.3;
}

.wishlist-page__title {
  margin-bottom: var(--spacing-xs);
  color: var(--color-text-primary);
  font-size: var(--font-size-xl);
  font-weight: 600;
  letter-spacing: 1px;
}

.wishlist-page__description {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: 1.7;
}

.wishlist-page__body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 240px;
  align-items: start;
  gap: var(--spacing-xl);
}

.wishlist-page__aside {
  position: sticky;
  top: 110px;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-sm);
  text-align: center;
}

.wishlist-page__aside-text {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: 1.6;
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

@media (max-width: 768px) {
  .wishlist-page__body {
    grid-template-columns: minmax(0, 1fr);
    gap: var(--spacing-lg);
  }

  /* 小螢幕把許願入口放在排行上方，避免長清單把它推到最底 */
  .wishlist-page__aside {
    position: static;
    order: -1;
    flex-direction: row;
    align-items: center;
    gap: var(--spacing-md);
    text-align: left;
  }

  .wishlist-page__aside > :first-child {
    flex: 0 0 140px;
  }
}

@media (max-width: 640px) {
  .wishlist-page {
    width: calc(100% - (var(--spacing-md) * 2));
  }

  .wishlist-page__card {
    padding: var(--spacing-md);
  }

  .wishlist-page__aside > :first-child {
    flex-basis: 110px;
  }
}
</style>
