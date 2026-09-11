<script setup lang="ts">
import { computed } from 'vue'
import RatingStar from './RatingStar.vue'

interface Props {
  rating: number
  maxRating?: number
  size?: 'sm' | 'md' | 'lg'
  label?: string
}

const props = withDefaults(defineProps<Props>(), {
  maxRating: 5,
  size: 'md',
  label: '',
})

const displayRating = computed(() => Number.isFinite(props.rating) ? Math.min(props.maxRating, Math.max(0, props.rating)) : 0)
</script>

<template>
  <div
    class="star-rating"
    :class="`star-rating--${size}`"
    role="img"
    :aria-label="`${label ? `${label}: ` : ''}${displayRating} 顆星，滿分 ${maxRating} 顆星`"
  >
    <span v-if="label" class="star-rating__label">{{ label }}</span>
    <div class="star-rating__stars">
      <RatingStar
        v-for="i in maxRating"
        :key="i"
        class="star-rating__star"
        :fill="displayRating - (i - 1)"
      />
    </div>
  </div>
</template>

<style scoped>
.star-rating {
  display: flex;
  align-items: center;
  gap: 0.75em; /* 文字與星星間距依字體比例 */
}

.star-rating__label {
  font-weight: 500;
  color: var(--color-text-primary);
  width: 4em; /* 固定與「教師風格」四字同寬 */
  flex-shrink: 0;
}

.star-rating__stars {
  display: flex;
  align-items: center;
  justify-content: flex-start; /* 星星區靠左對齊 */
  gap: var(--spacing-xs);
}

/* 尺寸變體 */
.star-rating--sm .star-rating__star {
  width: 16px;
  height: 16px;
}

.star-rating--sm .star-rating__label {
  font-size: var(--font-size-xs);
  width: 4em;
}

.star-rating--md .star-rating__star {
  width: 22px;
  height: 22px;
}

.star-rating--md .star-rating__label {
  font-size: var(--font-size-sm);
}

.star-rating--lg .star-rating__star {
  width: 28px;
  height: 28px;
}

.star-rating--lg .star-rating__label {
  font-size: var(--font-size-base);
  width: 4em;
}
</style>
