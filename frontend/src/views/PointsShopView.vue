<script setup lang="ts">
import type { MyPoints } from '@/api/points'
import { onMounted, ref } from 'vue'
import { getMyPoints } from '@/api/points'
import MarketStall from '@/components/points/MarketStall.vue'
import PointsWallet from '@/components/points/PointsWallet.vue'
import VendingMachine from '@/components/points/VendingMachine.vue'

const points = ref<MyPoints | null>(null)
const pointsFailed = ref(false)

onMounted(async () => {
  try {
    points.value = await getMyPoints()
  }
  catch {
    pointsFailed.value = true
  }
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
          寫評價存積分，之後可以在這裡兌換。商品陸續上架中。
        </p>
      </div>
      <PointsWallet :points="points" :failed="pointsFailed" />
    </header>

    <div class="points-shop__floor">
      <VendingMachine :balance="points?.balance ?? null" />
      <MarketStall />
    </div>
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
