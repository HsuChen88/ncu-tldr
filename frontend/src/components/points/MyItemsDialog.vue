<script setup lang="ts">
import type { Purchase } from '@/api/shop'
import { computed, ref, watch } from 'vue'
import { getMyPurchases } from '@/api/shop'
import { productIcon } from '@/utils/shopItems'
import ShopModal from './ShopModal.vue'

const props = defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  close: []
}>()

const items = ref<Purchase[]>([])
const total = ref(0)
const isLoading = ref(false)
const failed = ref(false)

/** 同一種商品合併成一格，顯示持有數量 */
const groups = computed(() => {
  const byProduct = new Map<string, { productId: string, name: string, count: number }>()
  for (const item of items.value) {
    const group = byProduct.get(item.productId)
    if (group)
      group.count += 1
    else
      byProduct.set(item.productId, { productId: item.productId, name: item.productName, count: 1 })
  }
  return [...byProduct.values()]
})

function formatTime(value: string): string {
  return new Date(value).toLocaleString('zh-TW', { hour12: false })
}

async function load(): Promise<void> {
  isLoading.value = true
  failed.value = false
  try {
    const page = await getMyPurchases()
    items.value = page.items
    total.value = page.total
  }
  catch {
    failed.value = true
  }
  finally {
    isLoading.value = false
  }
}

watch(() => props.open, (open) => {
  if (open)
    load()
}, { immediate: true })
</script>

<template>
  <ShopModal :open="open" title="我的東西" @close="emit('close')">
    <div class="items" data-test="my-items">
      <header class="items__header">
        <h2 class="items__title">
          我的東西
        </h2>
        <button type="button" class="items__close" aria-label="關閉" @click="emit('close')">
          ✕
        </button>
      </header>

      <p v-if="isLoading && items.length === 0" class="items__state">
        載入中...
      </p>
      <p v-else-if="failed" class="items__state" role="alert">
        無法載入，請稍後再試。
      </p>
      <p v-else-if="items.length === 0" class="items__state">
        還沒有買過東西，去販賣機挑一個吧！
      </p>

      <template v-else>
        <ul class="items__grid" aria-label="持有商品">
          <li v-for="group in groups" :key="group.productId" class="items__tile" data-test="item-tile">
            <span class="items__icon" aria-hidden="true">{{ productIcon(group.productId) }}</span>
            <span class="items__name">{{ group.name }}</span>
            <span class="items__count">× {{ group.count }}</span>
          </li>
        </ul>

        <h3 class="items__subtitle">
          購買紀錄（{{ total }}）
        </h3>
        <ul class="items__history">
          <li v-for="item in items" :key="item.id" class="items__row" data-test="purchase-row">
            <span>{{ productIcon(item.productId) }} {{ item.productName }}</span>
            <span class="items__time">{{ formatTime(item.createdAt) }}</span>
            <span class="items__price">-{{ item.price }}</span>
          </li>
        </ul>
      </template>
    </div>
  </ShopModal>
</template>

<style scoped>
.items__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--spacing-md);
}

.items__title {
  margin: 0;
  font-size: var(--font-size-xl);
  font-weight: 900;
  color: var(--color-text-primary);
}

.items__close {
  width: 36px;
  height: 36px;
  border: 0;
  border-radius: 50%;
  background: var(--color-background-alt);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.items__state {
  padding: var(--spacing-lg) 0;
  text-align: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.items__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(110px, 1fr));
  gap: var(--spacing-sm);
  margin: 0 0 var(--spacing-md);
  padding: 0;
  list-style: none;
}

.items__tile {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: var(--spacing-sm);
  border-radius: var(--radius-lg);
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.items__icon {
  font-size: 34px;
}

.items__name {
  font-size: var(--font-size-sm);
  font-weight: 700;
  color: var(--color-text-primary);
}

.items__count {
  font-size: var(--font-size-xs);
  font-weight: 800;
  color: #b07a12;
}

.items__subtitle {
  margin: 0 0 var(--spacing-xs);
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.items__history {
  margin: 0;
  padding: 0;
  list-style: none;
}

.items__row {
  display: grid;
  grid-template-columns: 1fr auto auto;
  gap: var(--spacing-sm);
  align-items: center;
  padding: 6px 0;
  border-top: 1px dashed #ecd9a3;
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
}

.items__time {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.items__price {
  font-weight: 800;
  color: var(--color-error);
  font-variant-numeric: tabular-nums;
}
</style>
