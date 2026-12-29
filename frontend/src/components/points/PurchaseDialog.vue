<script setup lang="ts">
import type { PurchaseResult } from '@/api/shop'
import { productIcon } from '@/utils/shopItems'
import ShopModal from './ShopModal.vue'

defineProps<{
  result: PurchaseResult | null
}>()

const emit = defineEmits<{
  close: []
  openItems: []
}>()
</script>

<template>
  <ShopModal :open="result != null" title="購買成功" @close="emit('close')">
    <div v-if="result" class="bought" data-test="purchase-dialog">
      <div class="bought__burst" aria-hidden="true">
        <span class="bought__icon">{{ productIcon(result.purchase.productId) }}</span>
      </div>
      <h2 class="bought__title">
        購買成功！
      </h2>
      <p class="bought__name">
        {{ result.purchase.productName }}
      </p>
      <dl class="bought__receipt">
        <div>
          <dt>花費</dt>
          <dd>{{ result.purchase.price }} 點</dd>
        </div>
        <div>
          <dt>剩餘</dt>
          <dd>{{ result.balance.toLocaleString('zh-TW') }} 點</dd>
        </div>
      </dl>
      <p class="bought__hint">
        已放進「我的東西」。抽獎券與折價券的使用方式即將公布。
      </p>
      <div class="bought__actions">
        <button type="button" class="bought__button bought__button--primary" data-action="open-items" @click="emit('openItems')">
          查看我的東西
        </button>
        <button type="button" class="bought__button" data-action="close" @click="emit('close')">
          繼續逛
        </button>
      </div>
    </div>
  </ShopModal>
</template>

<style scoped>
.bought {
  text-align: center;
}

.bought__burst {
  display: grid;
  place-items: center;
  width: 112px;
  height: 112px;
  margin: 0 auto var(--spacing-sm);
  border-radius: 50%;
  background:
    repeating-conic-gradient(from 0deg, rgba(255, 210, 63, 0.35) 0 12deg, transparent 12deg 24deg),
    radial-gradient(circle, #fff6cf 0 45%, transparent 46%);
}

.bought__icon {
  font-size: 52px;
  animation: bought-pop 0.4s cubic-bezier(0.3, 1.6, 0.6, 1) both;
}

@keyframes bought-pop {
  from {
    transform: scale(0.3);
    opacity: 0;
  }
}

.bought__title {
  margin: 0;
  font-size: var(--font-size-xl);
  font-weight: 900;
  color: var(--color-text-primary);
}

.bought__name {
  margin: 4px 0 var(--spacing-md);
  font-size: var(--font-size-lg);
  font-weight: 700;
  color: #b4232f;
}

.bought__receipt {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--spacing-sm);
  margin: 0 0 var(--spacing-md);
  padding: var(--spacing-sm);
  border: 1px dashed #e2c98a;
  border-radius: var(--radius-md);
  background: #fffaf0;
}

.bought__receipt dt {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.bought__receipt dd {
  margin: 2px 0 0;
  font-size: var(--font-size-lg);
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  color: var(--color-text-primary);
}

.bought__hint {
  margin: 0 0 var(--spacing-md);
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.bought__actions {
  display: flex;
  gap: var(--spacing-sm);
  justify-content: center;
}

.bought__button {
  min-width: 112px;
  height: 42px;
  padding: 0 18px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
  font-weight: 700;
}

.bought__button--primary {
  border-color: #c99a2e;
  background: linear-gradient(180deg, #fff1b8, #f2c94c);
  color: #5a3d00;
}

@media (prefers-reduced-motion: reduce) {
  .bought__icon {
    animation: none;
  }
}
</style>
