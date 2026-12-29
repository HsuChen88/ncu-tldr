<script setup lang="ts">
// 許願池的許願按鈕：未登入時提示登入，登入後開啟許願表單
import { shallowRef } from 'vue'
import wishingWellImg from '@/assets/wishing_well_spritual_no_bg.png'
import { useAuthStore } from '@/stores/useAuthStore'
import { useLoginPromptStore } from '@/stores/useLoginPromptStore'
import WishingWellFormToast from './WishingWellFormToast.vue'

const authStore = useAuthStore()
const loginPrompt = useLoginPromptStore()
const showWishForm = shallowRef(false)

function openWishForm() {
  if (!authStore.isLoggedIn) {
    loginPrompt.open()
    return
  }
  showWishForm.value = true
}
</script>

<template>
  <div class="wish-button">
    <button
      type="button"
      class="wish-button__trigger"
      aria-label="許願池"
      @click="openWishForm"
    >
      <span class="wish-button__wrap">
        <img
          :src="wishingWellImg"
          alt="許願池"
          class="wish-button__img"
        >
        <span class="wish-button__hint">點此向課程女神許願</span>
      </span>
    </button>

    <WishingWellFormToast
      v-if="showWishForm"
      @close="showWishForm = false"
    />
  </div>
</template>

<style scoped>
.wish-button__trigger {
  display: block;
  width: 100%;
  padding: 0;
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  cursor: pointer;
  transition: opacity var(--transition-fast);
}

.wish-button__trigger:hover {
  opacity: 0.9;
}

.wish-button__wrap {
  position: relative;
  display: block;
  width: 100%;
}

.wish-button__img {
  display: block;
  width: 100%;
  height: auto;
  object-fit: contain;
  border-radius: var(--radius-md);
}

.wish-button__hint {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--font-size-sm);
  font-weight: 600;
  letter-spacing: 1px;
  color: rgba(255, 255, 255, 0.7);
  text-shadow: 0 2px 6px rgba(20, 48, 60, 0.28);
  transform-origin: center;
  animation: wish-button-hint-pulse 2.2s ease-in-out infinite;
  pointer-events: none;
}

.wish-button__trigger:hover .wish-button__hint {
  animation-duration: 1.7s;
}

@keyframes wish-button-hint-pulse {
  0%,
  100% {
    transform: translateY(0) scale(1);
    opacity: 0.42;
  }
  35% {
    transform: translateY(-4px) scale(1.08);
    opacity: 0.62;
  }
  65% {
    transform: translateY(1px) scale(0.95);
    opacity: 0.52;
  }
}

@media (prefers-reduced-motion: reduce) {
  .wish-button__hint {
    animation: none;
    opacity: 0.72;
  }
}
</style>
