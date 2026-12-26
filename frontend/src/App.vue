<script setup lang="ts">
import { computed } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
/**
 * NCU-TLDR 課程評價平台 - 主頁面
 * 設計風格：Soft Modern Academic
 */
import ConfirmDialog from './components/ConfirmDialog.vue'
import ErrorToast from './components/ErrorToast.vue'
import NavBar from './components/NavBar.vue'
import ScheduleBubble from './components/ScheduleBubble.vue'
import { useErrorStore } from './stores/useErrorStore'
import { useLoginPromptStore } from './stores/useLoginPromptStore'

// 全站唯一的錯誤視窗：所有未處理例外與 5xx/網路錯誤都由 useErrorStore 匯流至此
const errorStore = useErrorStore()
const loginPrompt = useLoginPromptStore()
const router = useRouter()
const route = useRoute()

/** 登入、註冊與維護頁是獨立流程，不放課表泡泡。 */
const SCHEDULE_HIDDEN_ROUTES = new Set(['login', 'register', 'maintenance'])
const showScheduleBubble = computed(() => !SCHEDULE_HIDDEN_ROUTES.has(String(route.name ?? '')))

function goToLogin() {
  loginPrompt.close()
  router.push({ name: 'login', query: { redirect: route.fullPath } })
}
</script>

<template>
  <div class="app">
    <!-- 導航列 -->
    <NavBar />

    <!-- 主要內容區 -->
    <main class="main">
      <RouterView />
    </main>

    <!-- 全站懸浮課表泡泡 -->
    <ScheduleBubble v-if="showScheduleBubble" />

    <!-- 全站錯誤回報視窗 -->
    <ErrorToast
      :visible="errorStore.visible"
      :title="errorStore.title"
      :message="errorStore.message"
      :context="errorStore.context"
      @close="errorStore.close"
    />

    <ConfirmDialog
      :visible="loginPrompt.visible"
      title="請先登入"
      description="登入帳號後即可使用此功能。"
      confirm-label="前往登入"
      cancel-label="稍後再說"
      @confirm="goToLogin"
      @cancel="loginPrompt.close"
    />

    <!-- 頁尾 -->
    <footer class="footer">
      <p class="footer__text">
        © 2026 NCU TLDR - 國立中央大學課程評價平台
      </p>
    </footer>
  </div>
</template>

<style scoped>
.app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.main {
  flex: 1;
  padding-top: 100px; /* 為固定導航列留空間 */
  padding-bottom: var(--spacing-2xl);
}

.footer {
  padding: var(--spacing-xl);
  text-align: center;
  border-top: 1px solid var(--color-background-alt);
}

.footer__text {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

/* 響應式設計 */
@media (max-width: 768px) {
  .main {
    padding-top: 80px;
  }
}
</style>
