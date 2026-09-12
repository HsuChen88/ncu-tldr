<script setup lang="ts">
import { useRouter } from 'vue-router'

const router = useRouter()
</script>

<template>
  <section class="maintenance-page">
    <h1>系統維護中</h1>
    <p>服務暫時無法使用，請稍後再試。</p>
    <button type="button" @click="router.push({ name: 'home' })">
      重新檢查
    </button>
    <RouterLink :to="{ name: 'login' }">
      管理員登入
    </RouterLink>
  </section>
</template>

<style scoped>
.maintenance-page {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--spacing-md);
  min-height: 60vh;
  padding: var(--spacing-lg);
  text-align: center;
}

.maintenance-page h1 {
  font-size: var(--font-size-2xl);
}

.maintenance-page p {
  color: var(--color-text-secondary);
}

.maintenance-page button {
  padding: var(--spacing-sm) var(--spacing-lg);
  border-radius: var(--radius-full);
  background: var(--color-accent-primary);
  color: white;
}
</style>
