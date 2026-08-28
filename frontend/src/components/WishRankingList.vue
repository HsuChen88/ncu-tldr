<script setup lang="ts">
import type { WishCourse } from '@/types'

withDefaults(defineProps<{
  wishes: WishCourse[]
  compact?: boolean
}>(), {
  compact: false,
})

const emit = defineEmits<{
  selectCourse: [course: WishCourse]
}>()
</script>

<template>
  <ol class="wish-ranking" :class="{ 'wish-ranking--compact': compact }">
    <li
      v-for="(course, index) in wishes"
      :key="course.courseId"
      class="wish-ranking__item"
      :class="{ 'wish-ranking__item--podium': index < 3 }"
    >
      <button
        type="button"
        class="wish-ranking__course"
        :aria-label="`查看第 ${index + 1} 名 ${course.title} 的課程詳情`"
        @click="emit('selectCourse', course)"
      >
        <span class="wish-ranking__number">{{ index + 1 }}</span>
        <span class="wish-ranking__info">
          <span class="wish-ranking__title">{{ course.title }}</span>
          <span class="wish-ranking__votes">{{ course.voteCount }} 人許願</span>
        </span>
      </button>
    </li>
  </ol>
</template>

<style scoped>
.wish-ranking {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-sm);
  margin: 0;
  padding: 0;
  list-style: none;
}

.wish-ranking__item {
  border: 1px solid rgba(127, 169, 184, 0.18);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.58);
  transition: transform var(--transition-fast), box-shadow var(--transition-fast), background var(--transition-fast);
}

.wish-ranking__item:hover {
  transform: translateY(-1px);
  background: rgba(255, 255, 255, 0.9);
  box-shadow: var(--shadow-sm);
}

.wish-ranking:not(.wish-ranking--compact) .wish-ranking__item--podium {
  border-color: rgba(127, 169, 184, 0.38);
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.94), rgba(226, 244, 242, 0.78));
}

.wish-ranking__course {
  display: flex;
  width: 100%;
  align-items: center;
  gap: var(--spacing-md);
  padding: var(--spacing-md) var(--spacing-lg);
  border: 0;
  border-radius: inherit;
  color: inherit;
  text-align: left;
  background: transparent;
  cursor: pointer;
}

.wish-ranking__course:focus-visible {
  outline: 3px solid rgba(127, 169, 184, 0.45);
  outline-offset: 2px;
}

.wish-ranking__number {
  display: grid;
  width: 38px;
  height: 38px;
  flex: 0 0 38px;
  place-items: center;
  border-radius: var(--radius-full);
  color: var(--color-accent-primary);
  font-weight: 700;
  background: rgba(127, 169, 184, 0.14);
}

.wish-ranking__item--podium .wish-ranking__number {
  color: white;
  background: var(--color-accent-primary);
}

.wish-ranking__info {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--spacing-md);
}

.wish-ranking__title {
  overflow-wrap: anywhere;
  color: var(--color-text-primary);
  font-weight: 600;
}

.wish-ranking__votes {
  flex-shrink: 0;
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
}

.wish-ranking--compact {
  gap: var(--spacing-xs);
}

.wish-ranking--compact .wish-ranking__item {
  border-color: transparent;
  background: transparent;
}

.wish-ranking--compact .wish-ranking__course {
  gap: var(--spacing-sm);
  padding: var(--spacing-sm) var(--spacing-md);
}

.wish-ranking--compact .wish-ranking__number {
  display: block;
  width: 20px;
  height: auto;
  flex-basis: 20px;
  border-radius: 0;
  color: var(--color-accent-primary);
  font-size: var(--font-size-sm);
  line-height: 1.4;
  background: transparent;
}

.wish-ranking--compact .wish-ranking__number::after {
  content: '.';
}

.wish-ranking--compact .wish-ranking__info {
  flex-wrap: wrap;
  justify-content: flex-start;
  gap: var(--spacing-xs);
  line-height: 1.4;
}

.wish-ranking--compact .wish-ranking__title {
  font-size: var(--font-size-sm);
}

.wish-ranking--compact .wish-ranking__votes {
  font-size: var(--font-size-xs);
}

.wish-ranking--compact .wish-ranking__votes::before {
  content: '(';
}

.wish-ranking--compact .wish-ranking__votes::after {
  content: ')';
}

@media (max-width: 640px) {
  .wish-ranking__course {
    align-items: flex-start;
    padding: var(--spacing-md);
  }

  .wish-ranking__info {
    flex-direction: column;
    align-items: flex-start;
    gap: var(--spacing-xs);
  }
}
</style>
