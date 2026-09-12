<script setup lang="ts">
defineProps<{ title: string }>()
</script>

<template>
  <section class="locked-panel" :aria-label="title">
    <h2 class="locked-panel__title">
      {{ title }}
    </h2>
    <div class="locked-panel__body">
      <span class="locked-panel__icon" aria-hidden="true">🔒</span>
      <p class="locked-panel__message">
        登入帳號以查看
      </p>
      <div v-if="$slots.actions" class="locked-panel__actions">
        <slot name="actions" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.locked-panel {
  padding: var(--spacing-lg) var(--spacing-xl);
  border-radius: var(--radius-xl);
  background: rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-md);
}

.locked-panel__title {
  color: var(--color-text-primary);
  font-size: var(--font-size-xl);
  font-weight: 800;
  text-align: center;
}

.locked-panel__body {
  min-height: 170px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--spacing-sm);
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
