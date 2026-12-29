<script setup lang="ts">
import type { MyPoints } from '@/api/points'
import type { Product, PurchaseResult } from '@/api/shop'
import { onMounted, ref } from 'vue'
import { getMyPoints } from '@/api/points'
import { getProducts } from '@/api/shop'
import MarketStall from '@/components/points/MarketStall.vue'
import MyItemsDialog from '@/components/points/MyItemsDialog.vue'
import PointsWallet from '@/components/points/PointsWallet.vue'
import PurchaseDialog from '@/components/points/PurchaseDialog.vue'
import VendingMachine from '@/components/points/VendingMachine.vue'

const points = ref<MyPoints | null>(null)
const pointsFailed = ref(false)
const products = ref<Product[]>([])
const lastPurchase = ref<PurchaseResult | null>(null)
const itemsOpen = ref(false)

async function loadPoints(): Promise<void> {
  try {
    points.value = await getMyPoints()
    pointsFailed.value = false
  }
  catch {
    pointsFailed.value = true
  }
}

async function loadProducts(): Promise<void> {
  try {
    products.value = await getProducts()
  }
  catch {
    products.value = []
  }
}

function onPurchased(result: PurchaseResult): void {
  if (points.value)
    points.value = { ...points.value, balance: result.balance }
  lastPurchase.value = result
  // 重新讀取，讓錢包紀錄也出現這筆扣點
  loadPoints()
}

function openItemsFromPurchase(): void {
  lastPurchase.value = null
  itemsOpen.value = true
}

onMounted(() => {
  loadPoints()
  loadProducts()
})
</script>

<template>
  <div class="points-shop">
    <header class="points-shop__header">
      <div>
        <h1 class="points-shop__title">
          積分商城
        </h1>
        <p class="points-shop__lead">
          寫評價存積分，選好商品後按投幣口就能購買。
        </p>
      </div>
      <div class="points-shop__actions">
        <button type="button" class="points-shop__bag" data-test="open-items" @click="itemsOpen = true">
          <span aria-hidden="true">🎒</span> 我的東西
        </button>
        <PointsWallet :points="points" :failed="pointsFailed" />
      </div>
    </header>

    <div class="points-shop__floor">
      <VendingMachine :balance="points?.balance ?? null" :products="products" @purchased="onPurchased" />
      <MarketStall />
    </div>

    <PurchaseDialog :result="lastPurchase" @close="lastPurchase = null" @open-items="openItemsFromPurchase" />
    <MyItemsDialog :open="itemsOpen" @close="itemsOpen = false" />
  </div>
</template>

<style scoped>
.points-shop {
  max-width: 1080px;
  margin: 0 auto;
  padding: var(--spacing-xl);
}

.points-shop__header {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-md);
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: var(--spacing-xl);
}

.points-shop__title {
  margin: 0;
  font-size: var(--font-size-2xl);
  font-weight: 900;
  color: var(--color-text-primary);
}

.points-shop__lead {
  margin: 4px 0 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.points-shop__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: center;
}

.points-shop__bag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 48px;
  padding: 0 18px;
  border: 2px solid #8a5a2b;
  border-radius: var(--radius-full);
  background: linear-gradient(180deg, #fffaf0, #f3e3c6);
  box-shadow: 0 3px 0 #8a5a2b;
  color: #5b3412;
  font-size: var(--font-size-sm);
  font-weight: 800;
  cursor: pointer;
  transition: transform var(--transition-fast), box-shadow var(--transition-fast);
}

.points-shop__bag:active {
  transform: translateY(2px);
  box-shadow: 0 1px 0 #8a5a2b;
}

.points-shop__floor {
  display: grid;
  grid-template-columns: minmax(300px, 5fr) minmax(320px, 6fr);
  gap: var(--spacing-xl);
  align-items: start;
}

@media (max-width: 820px) {
  .points-shop {
    padding: var(--spacing-md);
  }

  .points-shop__floor {
    grid-template-columns: 1fr;
  }
}
</style>
