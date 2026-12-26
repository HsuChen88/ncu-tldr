<script setup lang="ts">
import type { Course } from '@/types'
import { useFocusTrap } from '@vueuse/integrations/useFocusTrap'
import { computed, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useSavedCourses } from '@/composables/useSavedCourses'
import { buildWeeklySchedule, PERIOD_TIME_LABELS, PERIODS, slotKey, SUNDAY, WEEKDAYS } from '@/utils/timeSlots'

const props = defineProps<{
  visible: boolean
  /** 彈出動畫的起點（泡泡中心，viewport 座標）；沒給就從畫面中央放大。 */
  origin?: { x: number, y: number }
}>()
const emit = defineEmits<{ close: [] }>()

const router = useRouter()
const { savedCourses } = useSavedCourses()
const schedule = computed(() => buildWeeklySchedule(savedCourses.value))
const days = computed(() => schedule.value.hasSunday ? [...WEEKDAYS, SUNDAY] : WEEKDAYS)

const dialogRef = ref<HTMLElement | null>(null)
const { activate, deactivate } = useFocusTrap(dialogRef, { allowOutsideClick: true })

watch(() => props.visible, async (visible) => {
  if (visible) {
    await nextTick()
    activate()
  }
  else {
    deactivate()
  }
})

const originStyle = computed(() => {
  if (!props.origin)
    return {}
  return {
    '--sd-from-x': `${props.origin.x - window.innerWidth / 2}px`,
    '--sd-from-y': `${props.origin.y - window.innerHeight / 2}px`,
  }
})

function coursesAt(day: number, period: string): Course[] {
  return schedule.value.cells.get(slotKey(day, period)) ?? []
}

function slotCourseLabel(dayLabel: string, period: string, course: Course, conflict: boolean): string {
  return `週${dayLabel} 第${period}節：${course.name}${conflict ? '（衝堂）' : ''}`
}

function openCourse(course: Course) {
  emit('close')
  router.push({ name: 'course-detail', params: { id: course.id } })
}

function handleOverlayClick(e: MouseEvent) {
  if (e.target === e.currentTarget)
    emit('close')
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape')
    emit('close')
}
</script>

<template>
  <Teleport to="body">
    <Transition name="sd-pop">
      <div
        v-if="visible"
        class="sd__overlay"
        :style="originStyle"
        @click="handleOverlayClick"
        @keydown="handleKeydown"
      >
        <div
          ref="dialogRef"
          class="sd__panel"
          role="dialog"
          aria-modal="true"
          aria-labelledby="schedule-dialog-title"
        >
          <header class="sd__header">
            <div>
              <h3 id="schedule-dialog-title" class="sd__title">
                我的課表
              </h3>
              <p class="sd__subtitle">
                依「已儲存課程」即時排出，共 {{ savedCourses.length }} 門
              </p>
            </div>
            <button type="button" class="sd__close" aria-label="關閉課表" @click="emit('close')">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
                <path d="M18 6 6 18" />
                <path d="m6 6 12 12" />
              </svg>
            </button>
          </header>

          <p v-if="!savedCourses.length" class="sd__empty">
            尚未儲存任何課程。在課程卡片按下 ⚑ 儲存後，就會出現在這張課表上。
          </p>

          <div class="sd__grid-wrapper">
            <div class="sd__grid" :style="{ '--sd-days': days.length }">
              <div class="sd__corner" />
              <div v-for="day in days" :key="day.value" class="sd__day-header">
                {{ day.label }}
              </div>

              <template v-for="p in PERIODS" :key="p.value">
                <div class="sd__period-label">
                  <span class="sd__period-num">{{ p.label }}</span>
                  <span class="sd__period-time">{{ PERIOD_TIME_LABELS[p.value] }}</span>
                </div>
                <div
                  v-for="day in days"
                  :key="day.value"
                  class="sd__cell"
                  :class="{
                    'sd__cell--filled': coursesAt(day.value, p.value).length === 1,
                    'sd__cell--conflict': coursesAt(day.value, p.value).length > 1,
                  }"
                >
                  <button
                    v-for="course in coursesAt(day.value, p.value)"
                    :key="course.id"
                    type="button"
                    class="sd__course"
                    :title="`${course.name}（${course.teacher}）`"
                    :aria-label="slotCourseLabel(day.label, p.label, course, coursesAt(day.value, p.value).length > 1)"
                    @click="openCourse(course)"
                  >
                    {{ course.name }}
                  </button>
                </div>
              </template>
            </div>
          </div>

          <section v-if="schedule.unscheduled.length" class="sd__unscheduled" aria-label="未排定時段的課程">
            <h4 class="sd__unscheduled-title">
              未排定時段
            </h4>
            <ul class="sd__unscheduled-list">
              <li v-for="course in schedule.unscheduled" :key="course.id">
                <button type="button" class="sd__course sd__course--chip" @click="openCourse(course)">
                  {{ course.name }}
                </button>
              </li>
            </ul>
          </section>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.sd__overlay {
  position: fixed;
  inset: 0;
  z-index: 9000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--spacing-md);
  background: rgba(0, 0, 0, 0.25);
  backdrop-filter: blur(2px);
  -webkit-backdrop-filter: blur(2px);
}

.sd__panel {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 820px;
  max-height: 88vh;
  padding: var(--spacing-lg);
  box-sizing: border-box;
  overflow: hidden;
  background: var(--color-surface);
  border: 1px solid #dce5da;
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-xl);
}

.sd__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--spacing-md);
  margin-bottom: var(--spacing-md);
  flex-shrink: 0;
}

.sd__title {
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text-primary);
}

.sd__subtitle {
  margin-top: 2px;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.sd__close {
  display: grid;
  place-items: center;
  padding: var(--spacing-xs);
  border-radius: var(--radius-full);
  color: var(--color-text-muted);
  transition: all var(--transition-fast);
}

.sd__close:hover,
.sd__close:focus-visible {
  color: var(--color-text-primary);
  background: var(--color-background-alt);
}

.sd__empty {
  margin-bottom: var(--spacing-md);
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-md);
  background: var(--color-background-alt);
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.sd__grid-wrapper {
  flex: 1;
  overflow: auto;
}

.sd__grid {
  display: grid;
  grid-template-columns: 112px repeat(var(--sd-days), minmax(64px, 1fr));
  gap: 3px;
  min-width: max-content;
}

.sd__day-header {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: var(--spacing-xs) 0;
  background: var(--color-surface);
  text-align: center;
  font-size: var(--font-size-sm);
  font-weight: 600;
  color: var(--color-text-secondary);
}

.sd__period-label {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 2px;
  padding: 0 var(--spacing-xs);
}

.sd__period-num {
  font-size: var(--font-size-sm);
  font-weight: 600;
  line-height: 1;
  color: var(--color-text-secondary);
}

.sd__period-time {
  font-size: 10px;
  line-height: 1;
  color: var(--color-text-muted);
}

.sd__cell {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 1px;
  min-height: 38px;
  padding: 2px 4px;
  box-sizing: border-box;
  background: #fff;
  border: 1px solid #e6ebe6;
  border-radius: var(--radius-sm);
}

.sd__cell--filled {
  background: rgba(127, 169, 184, 0.16);
  border-color: rgba(127, 169, 184, 0.35);
}

.sd__cell--conflict {
  background: #fdecec;
  border-color: #f2c4c4;
}

.sd__course {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  width: 100%;
  padding: 0;
  border: 0;
  background: transparent;
  font: inherit;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.3;
  text-align: center;
  overflow-wrap: anywhere;
  color: var(--color-text-primary);
  cursor: pointer;
}

.sd__cell--conflict .sd__course {
  -webkit-line-clamp: 1;
  color: #9b3434;
}

.sd__course:hover,
.sd__course:focus-visible {
  text-decoration: underline;
}

.sd__unscheduled {
  flex-shrink: 0;
  margin-top: var(--spacing-md);
  padding-top: var(--spacing-sm);
  border-top: 1px solid var(--color-background-alt);
}

.sd__unscheduled-title {
  margin-bottom: var(--spacing-xs);
  font-size: var(--font-size-xs);
  font-weight: 600;
  color: var(--color-text-secondary);
}

.sd__unscheduled-list {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-xs);
  margin: 0;
  padding: 0;
  list-style: none;
}

.sd__course--chip {
  display: inline-block;
  width: auto;
  padding: 2px 10px;
  border-radius: var(--radius-full);
  background: var(--color-background-alt);
  font-size: var(--font-size-xs);
}

/* 從泡泡位置放大彈到畫面中央 */
.sd-pop-enter-active,
.sd-pop-leave-active {
  transition: opacity 0.22s ease;
}

.sd-pop-enter-active .sd__panel,
.sd-pop-leave-active .sd__panel {
  transition: transform 0.28s cubic-bezier(0.2, 0.9, 0.3, 1.1), opacity 0.22s ease;
}

.sd-pop-enter-from,
.sd-pop-leave-to {
  opacity: 0;
}

.sd-pop-enter-from .sd__panel,
.sd-pop-leave-to .sd__panel {
  transform: translate(var(--sd-from-x, 0), var(--sd-from-y, 0)) scale(0.15);
  opacity: 0;
}

@media (prefers-reduced-motion: reduce) {
  .sd-pop-enter-active .sd__panel,
  .sd-pop-leave-active .sd__panel {
    transition: opacity 0.15s ease;
  }

  .sd-pop-enter-from .sd__panel,
  .sd-pop-leave-to .sd__panel {
    transform: none;
  }
}

@media (max-width: 640px) {
  .sd__panel {
    padding: var(--spacing-md);
  }

  .sd__grid {
    grid-template-columns: 40px repeat(var(--sd-days), minmax(52px, 1fr));
  }

  .sd__period-time {
    display: none;
  }
}
</style>
