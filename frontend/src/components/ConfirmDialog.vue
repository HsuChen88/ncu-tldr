<script setup lang="ts">
import { ref, watch } from 'vue'

interface Props {
  visible: boolean
  title: string
  description?: string
  confirmLabel?: string
  cancelLabel?: string
  /**
   * Seconds the confirm button is locked before the user can click.
   * Pass 0 (default) to disable countdown.
   */
  countdown?: number
  /**
   * 'primary' – blue confirm button (right), light cancel button (left).
   * 'danger'  – muted confirm button (left, hover-red), dark cancel button (right).
   */
  confirmVariant?: 'primary' | 'danger'
}

const props = withDefaults(defineProps<Props>(), {
  description: undefined,
  confirmLabel: '確認',
  cancelLabel: '取消',
  countdown: 0,
  confirmVariant: 'primary',
})

const emit = defineEmits<{
  confirm: []
  cancel: []
}>()

const remaining = ref(0)
let timer: ReturnType<typeof setInterval> | null = null

function clearTimer() {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

watch(
  () => props.visible,
  (visible) => {
    if (visible && props.countdown > 0) {
      remaining.value = props.countdown
      timer = setInterval(() => {
        remaining.value -= 1
        if (remaining.value <= 0)
          clearTimer()
      }, 1000)
    }
    else {
      clearTimer()
      remaining.value = 0
    }
  },
)

function handleConfirm() {
  if (remaining.value > 0)
    return
  emit('confirm')
}
</script>

<template>
  <Teleport to="body">
    <Transition name="cd-overlay">
      <div
        v-if="visible"
        class="cd-overlay"
        @click="emit('cancel')"
      />
    </Transition>
    <Transition name="cd-dialog">
      <div
        v-if="visible"
        class="cd-dialog"
        :class="`cd-dialog--${confirmVariant}`"
        role="dialog"
        aria-modal="true"
      >
        <p class="cd-title">
          {{ title }}
        </p>
        <p
          v-if="description"
          class="cd-desc"
        >
          {{ description }}
        </p>
        <div class="cd-actions">
          <button
            type="button"
            class="cd-btn cd-btn--cancel"
            @click="emit('cancel')"
          >
            {{ cancelLabel }}
          </button>
          <button
            type="button"
            class="cd-btn cd-btn--confirm"
            :disabled="remaining > 0"
            @click="handleConfirm"
          >
            {{ remaining > 0 ? `${confirmLabel}（${remaining}）` : confirmLabel }}
          </button>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
/* ── Overlay ─────────────────────────────────────────────────────────────── */
.cd-overlay {
  position: fixed;
  inset: 0;
  z-index: 9400;
  background: rgba(0, 0, 0, 0.4);
  backdrop-filter: blur(2px);
  -webkit-backdrop-filter: blur(2px);
  cursor: default;
}

/* ── Dialog box ──────────────────────────────────────────────────────────── */
.cd-dialog {
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  z-index: 9401;
  width: min(360px, 90vw);
  padding: var(--spacing-xl);
  background: var(--color-surface);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-xl);
  border: 1px solid rgba(127, 169, 184, 0.15);
  display: flex;
  flex-direction: column;
  gap: var(--spacing-sm);
}

/* ── Typography ──────────────────────────────────────────────────────────── */
.cd-title {
  font-size: var(--font-size-lg);
  font-weight: 700;
  color: var(--color-text-primary);
  text-align: center;
  line-height: 1.4;
}

.cd-desc {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  text-align: center;
  line-height: 1.6;
  margin-bottom: var(--spacing-xs);
}

/* ── Actions row ─────────────────────────────────────────────────────────── */
.cd-actions {
  display: flex;
  gap: var(--spacing-sm);
  margin-top: var(--spacing-sm);
}

/* danger variant: flip button order so the destructive action is on the left */
.cd-dialog--danger .cd-actions {
  flex-direction: row-reverse;
}

/* ── Shared button base ──────────────────────────────────────────────────── */
.cd-btn {
  flex: 1;
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-full);
  font-size: var(--font-size-sm);
  font-weight: 600;
  border: 1px solid transparent;
  cursor: pointer;
  transition: all var(--transition-fast);
  min-width: 80px;
}

/* ── Cancel button ───────────────────────────────────────────────────────── */

/* primary variant: light cancel on the left */
.cd-dialog--primary .cd-btn--cancel {
  background: var(--color-background-alt);
  color: var(--color-text-secondary);
}

.cd-dialog--primary .cd-btn--cancel:hover {
  background: var(--color-background);
  color: var(--color-text-primary);
}

/* danger variant: prominent dark cancel on the right */
.cd-dialog--danger .cd-btn--cancel {
  background: var(--color-text-primary);
  color: white;
}

.cd-dialog--danger .cd-btn--cancel:hover {
  opacity: 0.85;
}

/* ── Confirm button ──────────────────────────────────────────────────────── */

/* primary variant: blue accent */
.cd-dialog--primary .cd-btn--confirm {
  background: var(--color-accent-primary);
  color: white;
}

.cd-dialog--primary .cd-btn--confirm:hover {
  background: var(--color-text-primary);
  transform: translateY(-1px);
  box-shadow: var(--shadow-md);
}

/* danger variant: muted outlined, hover turns red */
.cd-dialog--danger .cd-btn--confirm {
  background: var(--color-tag-bg);
  color: var(--color-text-muted);
  border-color: var(--color-text-muted);
}

.cd-dialog--danger .cd-btn--confirm:not(:disabled):hover {
  background: #e57373;
  border-color: #e57373;
  color: white;
}

.cd-dialog--danger .cd-btn--confirm:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* ── Transitions ─────────────────────────────────────────────────────────── */
.cd-overlay-enter-active,
.cd-overlay-leave-active {
  transition: opacity var(--transition-normal);
}

.cd-overlay-enter-from,
.cd-overlay-leave-to {
  opacity: 0;
}

.cd-dialog-enter-active,
.cd-dialog-leave-active {
  transition: opacity var(--transition-normal), transform var(--transition-normal);
}

.cd-dialog-enter-from,
.cd-dialog-leave-to {
  opacity: 0;
  transform: translate(-50%, -50%) scale(0.95);
}
</style>
