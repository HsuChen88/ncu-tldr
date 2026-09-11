<script setup lang="ts">
import { computed, useId } from 'vue'

const props = withDefaults(defineProps<{ fill?: number }>(), { fill: 1 })
const gradientId = useId()
const offset = computed(() => `${Number.isFinite(props.fill) ? Math.round(Math.min(1, Math.max(0, props.fill)) * 1000000) / 10000 : 0}%`)
</script>

<template>
  <svg class="rating-star" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient :id="gradientId">
        <stop :offset="offset" stop-color="var(--color-star-filled)" />
        <stop :offset="offset" stop-color="var(--color-star-empty)" />
      </linearGradient>
    </defs>
    <path
      :fill="`url(#${gradientId})`"
      d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"
    />
  </svg>
</template>

<style scoped>
.rating-star {
  display: block;
  width: 100%;
  height: 100%;
  flex-shrink: 0;
}
</style>
