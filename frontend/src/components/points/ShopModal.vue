<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps<{
  open: boolean
  title: string
}>()

const emit = defineEmits<{
  close: []
}>()

const dialog = ref<HTMLElement | null>(null)
let returnFocus: HTMLElement | null = null

function focusables(): HTMLElement[] {
  return Array.from(dialog.value?.querySelectorAll<HTMLElement>('button, [href], input, [tabindex]:not([tabindex="-1"])') ?? [])
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    event.preventDefault()
    emit('close')
    return
  }
  if (event.key !== 'Tab')
    return
  const items = focusables()
  if (items.length === 0)
    return
  const first = items[0]!
  const last = items.at(-1)!
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last.focus()
  }
  else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first.focus()
  }
}

watch(() => props.open, async (open) => {
  if (open) {
    returnFocus = document.activeElement as HTMLElement | null
    await nextTick()
    ;(focusables()[0] ?? dialog.value)?.focus()
  }
  else {
    returnFocus?.focus()
    returnFocus = null
  }
}, { immediate: true })

onBeforeUnmount(() => returnFocus?.focus())
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="shop-modal" @keydown="onKeydown">
      <div class="shop-modal__backdrop" data-test="modal-backdrop" @click="emit('close')" />
      <div
        ref="dialog"
        class="shop-modal__dialog"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
        tabindex="-1"
      >
        <slot />
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.shop-modal {
  position: fixed;
  inset: 0;
  z-index: 9000;
  display: grid;
  place-items: center;
  padding: var(--spacing-md);
}

.shop-modal__backdrop {
  position: absolute;
  inset: 0;
  background: rgba(20, 24, 30, 0.45);
}

.shop-modal__dialog {
  position: relative;
  width: min(440px, 100%);
  max-height: min(640px, 90vh);
  overflow-y: auto;
  padding: var(--spacing-lg);
  border-radius: 20px;
  background: #fffdf7;
  box-shadow: var(--shadow-xl);
  animation: shop-modal-in 0.22s ease-out;
}

.shop-modal__dialog:focus {
  outline: none;
}

@keyframes shop-modal-in {
  from {
    opacity: 0;
    transform: translateY(12px) scale(0.96);
  }
}

@media (prefers-reduced-motion: reduce) {
  .shop-modal__dialog {
    animation: none;
  }
}
</style>
