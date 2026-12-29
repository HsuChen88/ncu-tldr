<script setup lang="ts">
import type { MyPoints } from '@/api/points'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { formatPointAmount, pointReasonLabel } from '@/utils/pointLabels'

defineProps<{
  points: MyPoints | null
  failed: boolean
}>()

const open = ref(false)
const root = ref<HTMLElement | null>(null)

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString('zh-TW')
}

function historyLabel(entry: MyPoints['entries'][number]): string {
  const label = pointReasonLabel(entry.reasonCode)
  return entry.reversesEntryId != null ? `收回：${label}` : label
}

function onDocumentClick(event: MouseEvent): void {
  if (open.value && root.value && !root.value.contains(event.target as Node))
    open.value = false
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape')
    open.value = false
}

onMounted(() => document.addEventListener('click', onDocumentClick))
onBeforeUnmount(() => document.removeEventListener('click', onDocumentClick))
</script>

<template>
  <div ref="root" class="wallet" @keydown="onKeydown">
    <button
      type="button"
      class="wallet__button"
      :aria-expanded="open"
      aria-controls="wallet-history"
      :disabled="!points"
      @click="open = !open"
    >
      <span class="wallet__coins" aria-hidden="true">
        <span class="wallet__coin wallet__coin--back" />
        <span class="wallet__coin wallet__coin--mid" />
        <span class="wallet__coin wallet__coin--front">點</span>
      </span>
      <span class="wallet__label">我的積分</span>
      <span v-if="points" class="wallet__balance" data-test="balance">{{ points.balance.toLocaleString('zh-TW') }}</span>
      <span v-else-if="failed" class="wallet__balance wallet__balance--muted" role="alert">無法載入</span>
      <span v-else class="wallet__balance wallet__balance--muted">…</span>
    </button>

    <div v-if="open && points" id="wallet-history" class="wallet__panel" role="dialog" aria-label="積分紀錄">
      <p class="wallet__rules">
        評價通過審核 +5，內容具體再 +20，課程第一則評價再 +15。評價被收合、刪除或修改重審時會先收回。
      </p>
      <p v-if="points.entries.length === 0" class="wallet__empty">
        還沒有積分紀錄，寫一則評價開始存錢吧！
      </p>
      <ul v-else class="wallet__history">
        <li v-for="entry in points.entries" :key="entry.id" class="wallet__item" data-test="history-item">
          <span class="wallet__item-label">
            {{ historyLabel(entry) }}
            <span v-if="entry.courseTitle" class="wallet__item-course">{{ entry.courseTitle }}</span>
          </span>
          <span class="wallet__item-date">{{ formatDate(entry.createdAt) }}</span>
          <span
            class="wallet__item-amount"
            :class="{ 'wallet__item-amount--minus': entry.amount < 0, 'wallet__item-amount--void': entry.isRevoked }"
          >
            {{ formatPointAmount(entry.amount) }}
          </span>
        </li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.wallet {
  position: relative;
}

.wallet__button {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-height: 48px;
  padding: 6px 18px 6px 10px;
  border: 2px solid #c99a2e;
  border-radius: var(--radius-full);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.55), transparent 55%),
    linear-gradient(135deg, #fff4c9, #f7d774 55%, #e9b949);
  box-shadow: 0 3px 0 #b88722, 0 6px 14px rgba(150, 105, 20, 0.28);
  color: #5a3d00;
  cursor: pointer;
  transition: transform var(--transition-fast), box-shadow var(--transition-fast);
}

.wallet__button:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 4px 0 #b88722, 0 8px 18px rgba(150, 105, 20, 0.32);
}

.wallet__button:active:not(:disabled) {
  transform: translateY(2px);
  box-shadow: 0 1px 0 #b88722, 0 3px 8px rgba(150, 105, 20, 0.25);
}

.wallet__button:disabled {
  cursor: default;
}

.wallet__coins {
  position: relative;
  width: 40px;
  height: 34px;
}

.wallet__coin {
  position: absolute;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: radial-gradient(circle at 35% 30%, #fff8d6 0 18%, #f6cf55 40%, #d49a1c 100%);
  box-shadow: inset 0 0 0 3px #e2ad2f, inset 0 0 0 4px #b8801a, 0 2px 3px rgba(90, 60, 0, 0.35);
}

.wallet__coin--back {
  left: 12px;
  top: 0;
}

.wallet__coin--mid {
  left: 6px;
  top: 3px;
}

.wallet__coin--front {
  left: 0;
  top: 6px;
  display: grid;
  place-items: center;
  font-size: 13px;
  font-weight: 900;
  color: #8a5a00;
  text-shadow: 0 1px 0 #fff3b8;
}

.wallet__label {
  font-size: var(--font-size-xs);
  font-weight: 700;
  letter-spacing: 0.04em;
}

.wallet__balance {
  min-width: 2ch;
  font-size: 1.6rem;
  font-weight: 900;
  line-height: 1;
  font-variant-numeric: tabular-nums;
  color: #4a3100;
  text-shadow: 0 1px 0 rgba(255, 255, 255, 0.7);
}

.wallet__balance--muted {
  font-size: var(--font-size-sm);
  font-weight: 700;
}

.wallet__panel {
  position: absolute;
  right: 0;
  top: calc(100% + 10px);
  z-index: 20;
  width: min(360px, 88vw);
  max-height: 420px;
  overflow-y: auto;
  padding: var(--spacing-md);
  border-radius: var(--radius-lg);
  border: 1px solid #ecd9a3;
  background: #fffdf5;
  box-shadow: var(--shadow-lg);
}

.wallet__rules {
  margin: 0 0 var(--spacing-sm);
  font-size: var(--font-size-xs);
  line-height: 1.6;
  color: var(--color-text-muted);
}

.wallet__empty {
  margin: var(--spacing-md) 0;
  text-align: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.wallet__history {
  margin: 0;
  padding: 0;
  list-style: none;
}

.wallet__item {
  display: grid;
  grid-template-columns: 1fr auto auto;
  gap: var(--spacing-sm);
  align-items: center;
  padding: var(--spacing-sm) 0;
  border-top: 1px dashed #ecd9a3;
  font-size: var(--font-size-sm);
}

.wallet__item-label {
  min-width: 0;
  color: var(--color-text-primary);
}

.wallet__item-course {
  display: block;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  overflow-wrap: anywhere;
}

.wallet__item-date {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.wallet__item-amount {
  min-width: 40px;
  text-align: right;
  font-weight: 800;
  color: #2f8a4e;
  font-variant-numeric: tabular-nums;
}

.wallet__item-amount--minus {
  color: var(--color-error);
}

.wallet__item-amount--void {
  text-decoration: line-through;
  color: var(--color-text-muted);
}
</style>
