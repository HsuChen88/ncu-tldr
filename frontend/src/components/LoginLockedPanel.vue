<script setup lang="ts">
defineProps<{ title: string }>()
</script>

<template>
  <section class="locked-panel" :aria-label="title">
    <div class="locked-panel__preview" inert aria-hidden="true">
      <slot />
    </div>
    <div class="locked-panel__overlay">
      <div class="locked-panel__notice">
        <span class="locked-panel__icon" aria-hidden="true">🔒</span>
        <p class="locked-panel__message">
          登入帳號以查看
        </p>
        <div v-if="$slots.actions" class="locked-panel__actions">
          <slot name="actions" />
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.locked-panel {
  position: relative;
  isolation: isolate;
}

.locked-panel__preview {
  opacity: 0.62;
  filter: blur(2px);
  pointer-events: none;
  user-select: none;
}

.locked-panel__overlay {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--spacing-lg);
  border-radius: var(--radius-xl);
  background: rgba(255, 255, 255, 0.24);
}

.locked-panel__notice {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-md) var(--spacing-lg);
  border-radius: var(--radius-lg);
  background: rgba(255, 255, 255, 0.88);
  box-shadow:
    0 0 0 1px rgba(44, 62, 80, 0.08),
    0 0 20px 5px rgba(44, 62, 80, 0.2);
  text-align: center;
}

.locked-panel__icon {
  font-size: 2rem;
}

.locked-panel__message {
  color: var(--color-text-secondary);
  font-weight: 600;
}

.locked-panel__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--spacing-sm);
  margin-top: var(--spacing-sm);
}
</style>
