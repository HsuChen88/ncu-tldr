<script setup lang="ts">
import { ref } from 'vue'
import RatingStar from './RatingStar.vue'

interface Props {
  modelValue: number
  maxRating?: number
  label: string
}

const props = withDefaults(defineProps<Props>(), {
  maxRating: 5,
})

const emit = defineEmits<{
  'update:modelValue': [value: number]
}>()

const hoverIndex = ref(-1)

function selectStar(index: number) {
  const newValue = props.modelValue === index ? 0 : index
  emit('update:modelValue', newValue)
}

function getStarState(starIndex: number): 'full' | 'empty' {
  const activeIndex = hoverIndex.value >= 0 ? hoverIndex.value : props.modelValue
  return starIndex <= activeIndex ? 'full' : 'empty'
}
</script>

<template>
  <div
    class="star-input"
    role="radiogroup"
    :aria-label="`${label}評分`"
  >
    <span class="star-input__label">{{ label }}</span>
    <div
      class="star-input__stars"
      @mouseleave="hoverIndex = -1"
    >
      <button
        v-for="i in maxRating"
        :key="i"
        type="button"
        class="star-input__btn"
        :class="`star-input__btn--${getStarState(i)}`"
        :aria-label="`${i} 顆星`"
        :aria-pressed="modelValue === i"
        @mouseenter="hoverIndex = i"
        @click="selectStar(i)"
      >
        <RatingStar :fill="(hoverIndex >= 0 ? hoverIndex : modelValue) - (i - 1)" />
      </button>
    </div>
  </div>
</template>

<style scoped>
.star-input {
  display: flex;
  align-items: center;
  gap: 0.75em;
}

.star-input__label {
  font-size: var(--font-size-sm);
  font-weight: 500;
  color: var(--color-text-primary);
  width: 4em;
  flex-shrink: 0;
}

.star-input__stars {
  display: flex;
  gap: var(--spacing-xs);
}

.star-input__btn {
  width: 26px;
  height: 26px;
  padding: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: transform var(--transition-fast), color var(--transition-fast);
  border-radius: 2px;
}

.star-input__btn:hover {
  transform: scale(1.2);
}
</style>
