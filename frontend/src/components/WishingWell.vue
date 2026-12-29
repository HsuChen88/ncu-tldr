<script setup lang="ts">
import type { WishCourse } from '@/types'
// WishingWell 元件 - 許願池側邊欄
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import { useWishStore } from '@/stores/useWishStore'
import WishingWellWishButton from './WishingWellWishButton.vue'
import WishRankingList from './WishRankingList.vue'

const emit = defineEmits<{
  selectCourse: [course: WishCourse]
}>()

const wishStore = useWishStore()
const previewWishes = computed(() => wishStore.sortedWishes.slice(0, 5))

function handleSelectCourse(course: WishCourse) {
  emit('selectCourse', course)
}

onMounted(async () => {
  await wishStore.fetchWishlist()
})
</script>

<template>
  <aside class="wishing-well">
    <!-- 裝飾性背景卡片 -->
    <div class="wishing-well__bg-card wishing-well__bg-card--1" />
    <div class="wishing-well__bg-card wishing-well__bg-card--2" />

    <!-- 主卡片 -->
    <div class="wishing-well__card">
      <header class="wishing-well__header">
        <span class="wishing-well__icon">✨</span>
        <h2 class="wishing-well__title">
          許願池
        </h2>
      </header>

      <div class="wishing-well__body">
        <WishRankingList
          :wishes="previewWishes"
          compact
          @select-course="handleSelectCourse"
        />

        <RouterLink :to="{ name: 'wishlist' }" class="wishing-well__ranking-link">
          查看完整排行
        </RouterLink>

        <WishingWellWishButton class="wishing-well__wish" />
      </div>
    </div>
  </aside>
</template>

<style scoped>
.wishing-well {
  position: relative;
  width: 280px;
  flex-shrink: 0;
}

/* 裝飾性背景卡片 - 堆疊效果 */
.wishing-well__bg-card {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 100%;
  background: linear-gradient(135deg, var(--color-accent-teal) 0%, var(--color-accent-secondary) 100%);
  border-radius: var(--radius-lg);
  opacity: 0.6;
}

.wishing-well__bg-card--1 {
  transform: rotate(-3deg) translateX(-8px);
}

.wishing-well__bg-card--2 {
  transform: rotate(-1.5deg) translateX(-4px);
  opacity: 0.8;
}

/* 主卡片 */
.wishing-well__card {
  position: relative;
  background: var(--wishing-well-gradient);
  border-radius: var(--radius-lg);
  padding: var(--spacing-lg);
  box-shadow: var(--shadow-lg);
  border: 1px solid rgba(255, 255, 255, 0.5);
}

.wishing-well__header {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  margin-bottom: var(--spacing-lg);
  padding-bottom: var(--spacing-md);
  border-bottom: 1px solid rgba(127, 169, 184, 0.2);
}

.wishing-well__icon {
  font-size: var(--font-size-lg);
}

.wishing-well__title {
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text-primary);
  letter-spacing: 1px;
}

.wishing-well__body {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-lg);
}

.wishing-well__ranking-link {
  align-self: center;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 4px;
  transition: color var(--transition-fast);
}

.wishing-well__ranking-link:hover {
  color: var(--color-accent-primary);
}

.wishing-well__ranking-link:focus-visible {
  border-radius: var(--radius-sm);
  outline: 3px solid rgba(127, 169, 184, 0.45);
  outline-offset: 3px;
}

@media (max-width: 1024px) {
  .wishing-well {
    width: 100%;
  }

  .wishing-well__body {
    display: flex;
    flex-direction: row;
    align-items: stretch;
    gap: var(--spacing-md);
  }

  .wishing-well__body > :first-child {
    flex: 1 1 auto;
    min-width: 0;
  }

  .wishing-well__ranking-link {
    align-self: center;
    white-space: nowrap;
  }

  .wishing-well__wish {
    flex: 0 0 auto;
    min-width: 110px;
    max-width: 220px;
    display: flex;
    align-self: stretch;
  }

  .wishing-well__wish :deep(.wish-button__trigger) {
    display: flex;
    width: auto;
    align-items: stretch;
  }

  .wishing-well__wish :deep(.wish-button__wrap) {
    display: flex;
    width: 100%;
    min-height: 0;
  }

  .wishing-well__wish :deep(.wish-button__img) {
    width: auto;
    height: 100%;
  }
}

@media (max-width: 640px) {
  .wishing-well__wish {
    min-width: 88px;
    max-width: 140px;
  }
}
</style>
