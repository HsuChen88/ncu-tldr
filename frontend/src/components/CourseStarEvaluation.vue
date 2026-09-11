<script setup lang="ts">
import type { CourseRatings } from '@/types'

import StarRating from './StarRating.vue'

defineProps<{
  ratings: CourseRatings
}>()
</script>

<template>
  <section class="rating-card" aria-label="課程星星評價">
    <h2 class="rating-card__title">
      星星評價
    </h2>

    <div class="rating-card__metrics" aria-label="評分細項">
      <StarRating
        :rating="ratings.gain"
        label="收穫"
        size="md"
      />
      <StarRating
        :rating="ratings.highScore"
        label="分數"
        size="md"
      />
      <StarRating
        :rating="ratings.easiness"
        label="輕鬆"
        size="md"
      />
      <StarRating
        :rating="ratings.teacherStyle"
        label="教師風格"
        size="md"
      />
    </div>
  </section>
</template>

<style scoped>
.rating-card {
  padding: var(--spacing-lg);
  border-radius: var(--radius-xl);
  background:
    radial-gradient(circle at 5% 95%, rgba(203, 239, 242, 0.38), transparent 32%),
    radial-gradient(circle at 95% 8%, rgba(229, 238, 255, 0.42), transparent 30%),
    rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  box-shadow: var(--shadow-lg);
}

.rating-card__title {
  text-align: center;
  font-size: var(--font-size-xl);
  font-weight: 800;
  color: var(--color-text-primary);
  letter-spacing: 0.03em;
}

.rating-card__metrics {
  margin-top: var(--spacing-xl);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--spacing-md);
}
</style>
