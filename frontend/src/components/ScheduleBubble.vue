<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, useTemplateRef } from 'vue'
import { useSavedCourses } from '@/composables/useSavedCourses'
import ScheduleDialog from './ScheduleDialog.vue'

interface Position { x: number, y: number }

const SCHEDULE_BUBBLE_POSITION_KEY = 'ncu-tldr:schedule-bubble-position'
/** 移動超過這個距離才算拖移，否則視為點擊。 */
const DRAG_THRESHOLD = 4
const EDGE_GAP = 8

const { savedCourses } = useSavedCourses()
const bubble = useTemplateRef<HTMLButtonElement>('bubble')
/** null = 尚未拖移過，交給 CSS 放在預設的左下角。 */
const position = ref<Position | null>(null)
const open = shallowRef(false)
const origin = shallowRef<Position>()
const dragging = shallowRef(false)

let drag: { pointerId: number, startX: number, startY: number, offsetX: number, offsetY: number } | null = null
let suppressClick = false

const bubbleStyle = computed(() =>
  position.value
    ? { left: `${position.value.x}px`, top: `${position.value.y}px`, right: 'auto', bottom: 'auto' }
    : {},
)

function clamp(pos: Position): Position {
  const el = bubble.value
  const width = el?.offsetWidth ?? 0
  const height = el?.offsetHeight ?? 0
  return {
    x: Math.min(Math.max(EDGE_GAP, pos.x), Math.max(EDGE_GAP, window.innerWidth - width - EDGE_GAP)),
    y: Math.min(Math.max(EDGE_GAP, pos.y), Math.max(EDGE_GAP, window.innerHeight - height - EDGE_GAP)),
  }
}

function loadPosition(): Position | null {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(SCHEDULE_BUBBLE_POSITION_KEY) ?? 'null')
    if (parsed && typeof parsed === 'object') {
      const { x, y } = parsed as Record<string, unknown>
      if (typeof x === 'number' && typeof y === 'number' && Number.isFinite(x) && Number.isFinite(y))
        return { x, y }
    }
  }
  catch {}
  return null
}

function savePosition() {
  try {
    if (position.value)
      localStorage.setItem(SCHEDULE_BUBBLE_POSITION_KEY, JSON.stringify(position.value))
  }
  catch {}
}

function onPointerDown(e: PointerEvent) {
  if (e.button !== 0 || !bubble.value)
    return
  const rect = bubble.value.getBoundingClientRect()
  drag = { pointerId: e.pointerId, startX: e.clientX, startY: e.clientY, offsetX: e.clientX - rect.left, offsetY: e.clientY - rect.top }
  bubble.value.setPointerCapture?.(e.pointerId)
}

function onPointerMove(e: PointerEvent) {
  if (!drag || e.pointerId !== drag.pointerId)
    return
  if (!dragging.value && Math.hypot(e.clientX - drag.startX, e.clientY - drag.startY) < DRAG_THRESHOLD)
    return
  dragging.value = true
  position.value = clamp({ x: e.clientX - drag.offsetX, y: e.clientY - drag.offsetY })
}

function onPointerUp(e: PointerEvent) {
  if (!drag || e.pointerId !== drag.pointerId)
    return
  bubble.value?.releasePointerCapture?.(e.pointerId)
  drag = null
  if (dragging.value) {
    // 拖移結束時瀏覽器仍會補發一次 click，不能讓它打開課表。
    suppressClick = true
    dragging.value = false
    savePosition()
  }
}

function onPointerCancel() {
  drag = null
  dragging.value = false
}

function onClick() {
  if (suppressClick) {
    suppressClick = false
    return
  }
  const rect = bubble.value?.getBoundingClientRect()
  origin.value = rect ? { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 } : undefined
  open.value = true
}

async function close() {
  open.value = false
  await nextTick()
  bubble.value?.focus()
}

function onResize() {
  if (position.value)
    position.value = clamp(position.value)
}

onMounted(() => {
  const stored = loadPosition()
  if (stored)
    position.value = clamp(stored)
  window.addEventListener('resize', onResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
})
</script>

<template>
  <button
    ref="bubble"
    type="button"
    class="schedule-bubble"
    :class="{ 'schedule-bubble--dragging': dragging }"
    :style="bubbleStyle"
    aria-haspopup="dialog"
    :aria-expanded="open"
    :aria-label="`查看課表（已儲存 ${savedCourses.length} 門課程），可拖移`"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerCancel"
    @click="onClick"
  >
    <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="3" y="4" width="18" height="17" rx="2" />
      <path d="M3 9h18M9 9v12M15 9v12M3 15h18" />
    </svg>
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
  gap: 8px;
  padding: 12px 18px;
  background: #fff;
  border: 1px solid #dce5da;
  border-radius: var(--radius-full);
  box-shadow: 0 10px 36px #314a3520;
  color: #47694f;
  font: inherit;
  font-size: var(--font-size-sm);
  font-weight: 600;
  cursor: grab;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  animation: schedule-bubble-appear 350ms ease-out;
  transition: box-shadow var(--transition-fast), transform var(--transition-fast);
}

.schedule-bubble:hover,
.schedule-bubble:focus-visible {
  box-shadow: 0 12px 40px #314a3530, 0 0 0 3px rgba(127, 169, 184, 0.2);
  outline: none;
}

.schedule-bubble--dragging {
  cursor: grabbing;
  transform: scale(1.05);
  transition: none;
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
    padding: 12px;
  }

  .schedule-bubble__label {
    display: none;
  }
}
</style>
