<script setup lang="ts">
import { nextTick, shallowRef, useTemplateRef } from 'vue'
import { useSavedCourses } from '@/composables/useSavedCourses'
import CourseSprite from './CourseSprite.vue'
import ScheduleDialog from './ScheduleDialog.vue'

const { savedCourses } = useSavedCourses()
const bubble = useTemplateRef<HTMLButtonElement>('bubble')
const open = shallowRef(false)
const origin = shallowRef<{ x: number, y: number }>()

function onClick() {
  const rect = bubble.value?.getBoundingClientRect()
  origin.value = rect ? { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 } : undefined
  open.value = true
}

async function close() {
  open.value = false
  await nextTick()
  bubble.value?.focus()
}
</script>

<template>
  <button
    ref="bubble"
    type="button"
    class="schedule-bubble"
    aria-haspopup="dialog"
    :aria-expanded="open"
    :aria-label="`查看課表（已儲存 ${savedCourses.length} 門課程）`"
    @click="onClick"
  >
    <CourseSprite :size="40" />
    <span class="schedule-bubble__label">查看課表</span>
    <span v-if="savedCourses.length" class="schedule-bubble__badge" aria-hidden="true">{{ savedCourses.length }}</span>
  </button>

  <ScheduleDialog :visible="open" :origin="origin" @close="close" />
</template>

<style scoped>
.schedule-bubble {
  position: fixed;
  left: max(24px, env(safe-area-inset-left));
  bottom: max(28px, env(safe-area-inset-bottom));
  z-index: 50;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 8px 18px 8px 10px;
  background: #fff;
  border: 1px solid #dce5da;
  border-radius: var(--radius-full);
  box-shadow: 0 10px 36px #314a3520;
  color: #47694f;
  font: inherit;
  font-size: var(--font-size-sm);
  font-weight: 600;
  cursor: pointer;
  animation: schedule-bubble-appear 350ms ease-out;
  transition: box-shadow var(--transition-fast), transform var(--transition-fast);
}

.schedule-bubble:hover,
.schedule-bubble:focus-visible {
  box-shadow: 0 12px 40px #314a3530, 0 0 0 3px rgba(127, 169, 184, 0.2);
  outline: none;
}

.schedule-bubble__badge {
  display: inline-grid;
  place-items: center;
  min-width: 20px;
  height: 20px;
  padding: 0 5px;
  box-sizing: border-box;
  border-radius: var(--radius-full);
  background: var(--color-accent-primary);
  color: #fff;
  font-size: 11px;
  line-height: 1;
}

@keyframes schedule-bubble-appear {
  from { opacity: 0; transform: translateY(16px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (prefers-reduced-motion: reduce) {
  .schedule-bubble { animation: none; }
}

@media (max-width: 640px) {
  .schedule-bubble {
    left: 12px;
    bottom: max(18px, env(safe-area-inset-bottom));
    padding: 8px 12px 8px 8px;
  }

  .schedule-bubble__label {
    display: none;
  }
}
</style>
