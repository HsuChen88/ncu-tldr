<script setup lang="ts">
import { computed, ref } from 'vue'

interface Produce {
  id: string
  name: string
  icon: string
  /** 箱子裡疊幾顆，越多越滿 */
  count: number
}

const BACK_ROW: Produce[] = [
  { id: 'corn', name: '玉米', icon: '🌽', count: 3 },
  { id: 'pepper', name: '青椒', icon: '🫑', count: 4 },
  { id: 'onion', name: '洋蔥', icon: '🧅', count: 4 },
]

const FRONT_ROW: Produce[] = [
  { id: 'cabbage', name: '青菜', icon: '🥬', count: 3 },
  { id: 'tomato', name: '番茄', icon: '🍅', count: 5 },
  { id: 'carrot', name: '紅蘿蔔', icon: '🥕', count: 4 },
]

const picked = ref<string | null>(null)
const tilt = ref({ x: 0, y: 0 })

const chalkboard = computed(() => {
  const all = [...BACK_ROW, ...FRONT_ROW, { id: 'egg', name: '雞蛋', icon: '🥚', count: 0 }]
  const item = all.find(p => p.id === picked.value)
  return item ? `${item.name}・即將上架` : '今日砸貨 敬請期待'
})

function pick(id: string): void {
  picked.value = picked.value === id ? null : id
}

function onPointerMove(event: PointerEvent): void {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  tilt.value = {
    x: ((event.clientX - rect.left) / rect.width - 0.5) * 2,
    y: ((event.clientY - rect.top) / rect.height - 0.5) * 2,
  }
}

function onPointerLeave(): void {
  tilt.value = { x: 0, y: 0 }
}
</script>

<template>
  <section
    class="market"
    aria-labelledby="market-title"
    :style="{ '--tx': tilt.x, '--ty': tilt.y }"
    @pointermove="onPointerMove"
    @pointerleave="onPointerLeave"
  >
    <!-- 圖層 1：遠景街景 -->
    <div class="market__layer market__backdrop" aria-hidden="true">
      <span class="market__far-stall market__far-stall--a" />
      <span class="market__far-stall market__far-stall--b" />
      <span class="market__lantern market__lantern--a" />
      <span class="market__lantern market__lantern--b" />
    </div>

    <!-- 圖層 2：招牌 -->
    <div class="market__layer market__sign-layer">
      <div class="market__sign">
        <h2 id="market-title" class="market__sign-text">
          生鮮<em>砸</em>貨
        </h2>
      </div>
    </div>

    <!-- 圖層 3：雨棚 -->
    <div class="market__layer market__awning" aria-hidden="true" />

    <!-- 圖層 4：後排貨架 -->
    <div class="market__layer market__back-shelf">
      <span class="market__plank" aria-hidden="true" />
      <button
        v-for="item in BACK_ROW"
        :key="item.id"
        type="button"
        class="market__basket"
        :class="{ 'market__basket--picked': picked === item.id }"
        :aria-pressed="picked === item.id"
        :aria-label="`${item.name}，即將上架`"
        data-test="produce"
        @click="pick(item.id)"
      >
        <span class="market__pile" aria-hidden="true">
          <span v-for="n in item.count" :key="n" class="market__piece">{{ item.icon }}</span>
        </span>
      </button>
    </div>

    <!-- 圖層 5：前排攤桌與木箱 -->
    <div class="market__layer market__counter">
      <div class="market__crates">
        <button
          type="button"
          class="market__crate market__crate--eggs"
          :class="{ 'market__crate--picked': picked === 'egg' }"
          :aria-pressed="picked === 'egg'"
          aria-label="雞蛋，即將上架"
          data-test="produce"
          @click="pick('egg')"
        >
          <span class="market__egg-tray" aria-hidden="true">
            <span v-for="n in 6" :key="n" class="market__egg" />
          </span>
          <span class="market__crate-label">雞蛋</span>
        </button>
        <button
          v-for="item in FRONT_ROW"
          :key="item.id"
          type="button"
          class="market__crate"
          :class="{ 'market__crate--picked': picked === item.id }"
          :aria-pressed="picked === item.id"
          :aria-label="`${item.name}，即將上架`"
          data-test="produce"
          @click="pick(item.id)"
        >
          <span class="market__pile market__pile--crate" aria-hidden="true">
            <span v-for="n in item.count" :key="n" class="market__piece">{{ item.icon }}</span>
          </span>
          <span class="market__crate-label">{{ item.name }}</span>
        </button>
      </div>
      <div class="market__table" aria-hidden="true" />
    </div>

    <!-- 圖層 6：前景價格牌與小黑板 -->
    <div class="market__layer market__foreground">
      <div class="market__chalkboard" aria-live="polite" data-test="chalkboard">
        {{ chalkboard }}
      </div>
      <div class="market__smash" aria-hidden="true">
        <span class="market__price">原價</span>
        <span class="market__stamp">砸！</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.market {
  --tx: 0;
  --ty: 0;

  position: relative;
  min-height: 520px;
  border-radius: 22px;
  overflow: hidden;
  background: linear-gradient(180deg, #ffe8c7 0%, #ffd59a 55%, #f2b974 100%);
  box-shadow: 0 18px 30px rgba(140, 80, 20, 0.22);
  isolation: isolate;
}

.market__layer {
  position: absolute;
  left: 0;
  right: 0;
  transition: transform 0.25s ease-out;
}

/* 每一層依深度位移不同距離，產生視差 */
.market__backdrop {
  inset: 0;
  z-index: 0;
  transform: translate(calc(var(--tx) * -4px), calc(var(--ty) * -2px));
}

.market__sign-layer {
  top: 14px;
  z-index: 3;
  display: flex;
  justify-content: center;
  transform: translate(calc(var(--tx) * 6px), calc(var(--ty) * 3px));
}

.market__awning {
  top: 92px;
  height: 64px;
  z-index: 2;
  background: repeating-linear-gradient(90deg, #2f9a5a 0 36px, #f7f2e3 36px 72px);
  box-shadow: 0 10px 12px rgba(0, 0, 0, 0.18);
  -webkit-mask: radial-gradient(18px at 18px 100%, transparent 98%, #000) 0 0 / 36px 100%;
  mask: radial-gradient(18px at 18px 100%, transparent 98%, #000) 0 0 / 36px 100%;
  transform: translate(calc(var(--tx) * 3px), 0);
}

.market__back-shelf {
  top: 196px;
  padding-bottom: 14px;
  z-index: 4;
  display: flex;
  justify-content: center;
  gap: 18px;
  padding: 0 24px;
  transform: translate(calc(var(--tx) * 8px), calc(var(--ty) * 4px)) scale(0.92);
  filter: saturate(0.85);
}

.market__counter {
  bottom: 70px;
  z-index: 5;
  transform: translate(calc(var(--tx) * 14px), calc(var(--ty) * 6px));
}

.market__foreground {
  bottom: 10px;
  z-index: 6;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  padding: 0 34px 8px 18px;
  pointer-events: none;
  transform: translate(calc(var(--tx) * 22px), calc(var(--ty) * 10px));
}

/* ----- 遠景 ----- */
.market__far-stall {
  position: absolute;
  bottom: 40%;
  width: 34%;
  height: 26%;
  border-radius: 8px 8px 0 0;
  background: rgba(186, 110, 52, 0.25);
  filter: blur(1px);
}

.market__far-stall--a {
  left: -6%;
}

.market__far-stall--b {
  right: -8%;
  height: 32%;
}

.market__lantern {
  position: absolute;
  top: 70px;
  width: 22px;
  height: 30px;
  border-radius: 45%;
  background: radial-gradient(circle at 40% 35%, #ffd27a, #e2462f 70%);
  box-shadow: 0 0 18px rgba(255, 120, 60, 0.6);
}

.market__lantern--a {
  left: 8%;
}

.market__lantern--b {
  right: 8%;
}

/* ----- 招牌 ----- */
.market__sign {
  position: relative;
  padding: 10px 26px;
  border-radius: 10px;
  background:
    repeating-linear-gradient(0deg, rgba(0, 0, 0, 0.05) 0 2px, transparent 2px 9px),
    linear-gradient(180deg, #a8662f, #87501f);
  box-shadow: inset 0 0 0 3px #6d3e15, 0 8px 12px rgba(80, 40, 10, 0.35);
  transform: rotate(-2deg);
}

.market__sign::before,
.market__sign::after {
  content: '';
  position: absolute;
  top: -16px;
  width: 2px;
  height: 18px;
  background: #5b3412;
}

.market__sign::before {
  left: 20%;
}

.market__sign::after {
  right: 20%;
}

.market__sign-text {
  margin: 0;
  font-size: 1.7rem;
  font-weight: 900;
  letter-spacing: 0.12em;
  color: #fff4dc;
  text-shadow: 0 2px 0 #5b3412;
}

.market__sign-text em {
  display: inline-block;
  font-style: normal;
  color: #ffd23f;
  transform: rotate(-10deg) scale(1.2);
}

/* ----- 後排竹籃 ----- */
.market__plank {
  position: absolute;
  left: 6%;
  right: 6%;
  bottom: 0;
  height: 16px;
  border-radius: 3px;
  background: linear-gradient(180deg, #b07a3f, #8a5a2b);
  box-shadow: 0 8px 10px rgba(0, 0, 0, 0.2);
}

.market__basket {
  position: relative;
  z-index: 1;
  width: 104px;
  height: 64px;
  border: 0;
  border-radius: 0 0 40px 40px;
  background:
    repeating-linear-gradient(45deg, rgba(0, 0, 0, 0.1) 0 3px, transparent 3px 8px),
    repeating-linear-gradient(-45deg, rgba(0, 0, 0, 0.1) 0 3px, transparent 3px 8px),
    #c9944f;
  box-shadow: inset 0 6px 8px rgba(0, 0, 0, 0.25), 0 6px 8px rgba(0, 0, 0, 0.2);
  cursor: pointer;
}

/* ----- 堆疊的蔬果 ----- */
.market__pile {
  position: absolute;
  left: 50%;
  bottom: 32px;
  display: flex;
  flex-wrap: wrap-reverse;
  justify-content: center;
  width: 92px;
  transform: translateX(-50%);
  font-size: 26px;
  line-height: 1;
}

.market__pile--crate {
  bottom: 44px;
  width: 104px;
  font-size: 30px;
}

.market__piece {
  margin: 0 -4px -8px;
  filter: drop-shadow(0 3px 2px rgba(0, 0, 0, 0.3));
  transition: transform var(--transition-normal);
}

.market__piece:nth-child(2n) {
  transform: rotate(-12deg);
}

.market__piece:nth-child(3n) {
  transform: rotate(10deg) translateY(-2px);
}

.market__basket--picked .market__piece,
.market__crate--picked .market__piece {
  transform: translateY(-6px) rotate(-6deg);
}

/* ----- 前排木箱 ----- */
.market__crates {
  position: relative;
  z-index: 1;
  display: flex;
  justify-content: center;
  gap: 10px;
  padding: 0 14px;
}

.market__crate {
  position: relative;
  flex: 1 1 0;
  max-width: 120px;
  height: 78px;
  border: 0;
  border-radius: 4px;
  background:
    linear-gradient(180deg, transparent 0 30%, rgba(0, 0, 0, 0.18) 30% 33%, transparent 33% 63%, rgba(0, 0, 0, 0.18) 63% 66%, transparent 66%),
    linear-gradient(90deg, #d9a462, #c68a45);
  box-shadow: inset 0 0 0 3px #a56d2c, 0 8px 10px rgba(0, 0, 0, 0.25);
  cursor: pointer;
}

.market__crate-label {
  position: absolute;
  left: 50%;
  bottom: 8px;
  padding: 1px 8px;
  border-radius: 3px;
  background: #fffaf0;
  transform: translateX(-50%) rotate(-3deg);
  font-size: 12px;
  font-weight: 800;
  color: #6d3e15;
  white-space: nowrap;
}

.market__basket:focus-visible,
.market__crate:focus-visible {
  outline: 3px solid #2f9a5a;
  outline-offset: 3px;
}

.market__basket--picked,
.market__crate--picked {
  outline: 3px solid #ffd23f;
  outline-offset: 3px;
}

/* 雞蛋盒：紙漿蛋盤＋一排雞蛋 */
.market__egg-tray {
  position: absolute;
  left: 8px;
  right: 8px;
  bottom: 40px;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 2px;
  padding: 4px;
  border-radius: 6px;
  background: #c9b79a;
  box-shadow: inset 0 -4px 0 rgba(0, 0, 0, 0.12);
}

.market__egg {
  justify-self: center;
  width: 20px;
  height: 25px;
  border-radius: 50% 50% 50% 50% / 60% 60% 40% 40%;
  background: radial-gradient(circle at 35% 30%, #fffaf2 0 20%, #f3dfc0 65%, #ddc29a);
  box-shadow: 0 2px 2px rgba(0, 0, 0, 0.25);
}

.market__table {
  height: 34px;
  margin-top: -6px;
  background: linear-gradient(180deg, #8b5a2b, #6b4220);
  box-shadow: 0 10px 14px rgba(0, 0, 0, 0.25);
}

/* ----- 前景 ----- */
.market__chalkboard {
  max-width: 62%;
  padding: 10px 14px;
  border: 5px solid #9b6a3a;
  border-radius: 6px;
  background: #2f3b33;
  color: #f4f1e6;
  font-size: var(--font-size-sm);
  font-weight: 700;
  letter-spacing: 0.04em;
  box-shadow: 0 8px 12px rgba(0, 0, 0, 0.3);
  transform: rotate(-2deg);
}

.market__smash {
  position: relative;
  padding: 8px 14px;
  border-radius: 4px;
  background: #fffaf0;
  box-shadow: 0 6px 10px rgba(0, 0, 0, 0.25);
  transform: rotate(5deg);
}

.market__price {
  font-size: var(--font-size-sm);
  font-weight: 700;
  color: #8a8a8a;
  text-decoration: line-through 3px #d6392f;
}

.market__stamp {
  position: absolute;
  top: -22px;
  right: -14px;
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  border: 3px solid #d6392f;
  border-radius: 50%;
  color: #d6392f;
  font-size: 1.1rem;
  font-weight: 900;
  transform: rotate(-16deg);
  background: rgba(255, 250, 240, 0.85);
}

@media (max-width: 480px) {
  .market__basket {
    width: 84px;
  }

  .market__pile--crate {
    width: 84px;
    font-size: 24px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .market__layer {
    transform: none !important;
    transition: none;
  }

  .market__piece {
    transition: none;
  }
}
</style>
