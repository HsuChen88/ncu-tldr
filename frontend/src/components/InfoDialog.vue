<script setup lang="ts">
interface Props {
  visible: boolean
  title: string
  body?: string
  icon?: string
  buttonLabel?: string
}

withDefaults(defineProps<Props>(), {
  body: undefined,
  icon: undefined,
  buttonLabel: '好的',
})

const emit = defineEmits<{
  close: []
}>()
</script>

<template>
  <Teleport to="body">
    <Transition name="id-overlay">
      <div
        v-if="visible"
        class="id-overlay"
        @click="emit('close')"
      />
    </Transition>
    <Transition name="id-dialog">
      <div
        v-if="visible"
        class="id-dialog"
        role="alertdialog"
        aria-modal="true"
      >
        <p v-if="icon" class="id-icon">
          {{ icon }}
        </p>
        <p class="id-title">
          {{ title }}
        </p>
        <p v-if="body" class="id-body">
          {{ body }}
        </p>
        <button
          type="button"
          class="id-btn"
          @click="emit('close')"
        >
          {{ buttonLabel }}
        </button>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.id-overlay {
  position: fixed;
  inset: 0;
  z-index: 9400;
  background: rgba(0, 0, 0, 0.4);
  backdrop-filter: blur(2px);
  -webkit-backdrop-filter: blur(2px);
  cursor: default;
}

.id-dialog {
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  z-index: 9401;
  width: min(340px, 90vw);
  padding: var(--spacing-xl);
  background: var(--color-surface);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-xl);
  border: 1px solid rgba(127, 169, 184, 0.15);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--spacing-sm);
  text-align: center;
}

.id-icon {
  font-size: 2.5rem;
  line-height: 1;
  margin-bottom: var(--spacing-xs);
}

.id-title {
  font-size: var(--font-size-lg);
  font-weight: 700;
  color: var(--color-text-primary);
  line-height: 1.4;
}

.id-body {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  line-height: 1.6;
  margin-bottom: var(--spacing-xs);
}

.id-btn {
  margin-top: var(--spacing-sm);
  width: 100%;
  padding: var(--spacing-sm) var(--spacing-md);
  border-radius: var(--radius-full);
  background: var(--color-accent-primary);
  color: white;
  font-size: var(--font-size-sm);
  font-weight: 600;
  border: none;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.id-btn:hover {
  background: var(--color-text-primary);
  transform: translateY(-1px);
  box-shadow: var(--shadow-md);
}

.id-overlay-enter-active,
.id-overlay-leave-active {
  transition: opacity var(--transition-normal);
}

.id-overlay-enter-from,
.id-overlay-leave-to {
  opacity: 0;
}

.id-dialog-enter-active,
.id-dialog-leave-active {
  transition: opacity var(--transition-normal), transform var(--transition-normal);
}

.id-dialog-enter-from,
.id-dialog-leave-to {
  opacity: 0;
  transform: translate(-50%, -50%) scale(0.95);
}
</style>
