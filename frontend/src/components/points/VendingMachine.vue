<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  balance: number | null
}>()

interface Slot {
  code: string
  name: string
  icon: string
  tone: 'ticket' | 'coupon' | 'sticker'
}

const SHELVES: { label: string, slots: Slot[] }[] = [
  {
    label: '抽獎券',
    slots: ['A1', 'A2', 'A3'].map(code => ({ code, name: '抽獎券', icon: '🎟️', tone: 'ticket' as const })),
  },
  {
    label: '折價券',
    slots: ['B1', 'B2', 'B3'].map(code => ({ code, name: '折價券', icon: '🏷️', tone: 'coupon' as const })),
  },
  {
    label: '原創貼圖',
    slots: [
      { code: 'C1', name: 'TLDR 貼圖', icon: '🐬', tone: 'sticker' as const },
      { code: 'C2', name: 'TLDR 貼圖', icon: '📚', tone: 'sticker' as const },
      { code: 'C3', name: 'TLDR 貼圖', icon: '✨', tone: 'sticker' as const },
    ],
  },
]

const selected = ref<Slot | null>(null)

const display = computed(() => {
  if (selected.value)
    return `${selected.value.code} ${selected.value.name}・即將上架`
  return props.balance == null ? '請選擇商品' : `餘額 ${props.balance.toLocaleString('zh-TW')} 點`
})

function choose(slot: Slot): void {
  selected.value = selected.value?.code === slot.code ? null : slot
}
</script>

<template>
  <section class="vending" aria-labelledby="vending-title">
    <div class="vending__cabinet">
      <header class="vending__marquee">
        <h2 id="vending-title" class="vending__title">
          TLDR 販賣機
        </h2>
        <span class="vending__subtitle">抽獎券・折價券・原創貼圖</span>
      </header>

      <div class="vending__body">
        <div class="vending__glass">
          <div v-for="shelf in SHELVES" :key="shelf.label" class="vending__shelf">
            <button
              v-for="slot in shelf.slots"
              :key="slot.code"
              type="button"
              class="vending__slot"
              :class="[`vending__slot--${slot.tone}`, { 'vending__slot--selected': selected?.code === slot.code }]"
              :aria-pressed="selected?.code === slot.code"
              :aria-label="`${slot.code} ${slot.name}，即將上架`"
              data-test="vending-slot"
              @click="choose(slot)"
            >
              <span class="vending__product" aria-hidden="true">{{ slot.icon }}</span>
              <span class="vending__coil" aria-hidden="true" />
              <span class="vending__tag">{{ slot.code }}<small>即將上架</small></span>
            </button>
            <span class="vending__shelf-label">{{ shelf.label }}</span>
          </div>
          <span class="vending__glare" aria-hidden="true" />
        </div>

        <aside class="vending__panel" aria-label="操作面板">
          <output class="vending__display" aria-live="polite" data-test="vending-display">{{ display }}</output>
          <div class="vending__keypad" aria-hidden="true">
            <span v-for="key in ['A', 'B', 'C', '1', '2', '3']" :key="key" class="vending__key">{{ key }}</span>
          </div>
          <div class="vending__coin-slot" aria-hidden="true">
            <span class="vending__coin-slit" />
            <small>投幣口</small>
          </div>
        </aside>
      </div>

      <div class="vending__tray" aria-hidden="true">
        <span>取物口</span>
      </div>
    </div>
    <div class="vending__feet" aria-hidden="true">
      <span /><span />
    </div>
  </section>
</template>

<style scoped>
.vending {
  display: flex;
  flex-direction: column;
  align-items: stretch;
}

.vending__cabinet {
  padding: 14px;
  border-radius: 26px 26px 14px 14px;
  background:
    linear-gradient(90deg, rgba(0, 0, 0, 0.12), transparent 8%, transparent 92%, rgba(0, 0, 0, 0.16)),
    linear-gradient(180deg, #e9555f, #c7343f);
  box-shadow:
    inset 0 2px 0 rgba(255, 255, 255, 0.35),
    inset 0 -6px 0 rgba(0, 0, 0, 0.15),
    0 18px 30px rgba(120, 20, 30, 0.25);
}

.vending__marquee {
  margin-bottom: 12px;
  padding: 10px 14px;
  border-radius: 16px;
  background: linear-gradient(180deg, #fff7e6, #ffe6b0);
  box-shadow: inset 0 -3px 0 rgba(0, 0, 0, 0.08), 0 0 18px rgba(255, 220, 150, 0.55);
  text-align: center;
}

.vending__title {
  margin: 0;
  font-size: var(--font-size-xl);
  font-weight: 900;
  letter-spacing: 0.08em;
  color: #b4232f;
}

.vending__subtitle {
  font-size: var(--font-size-xs);
  color: #8a5a3a;
}

.vending__body {
  display: grid;
  grid-template-columns: 1fr 96px;
  gap: 12px;
}

.vending__glass {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px;
  border-radius: 12px;
  border: 4px solid #8f1f29;
  background: linear-gradient(180deg, #23323d, #1a252e);
  box-shadow: inset 0 8px 20px rgba(0, 0, 0, 0.45);
  overflow: hidden;
}

.vending__glare {
  position: absolute;
  inset: -20% auto -20% 12%;
  width: 28%;
  background: linear-gradient(100deg, transparent, rgba(255, 255, 255, 0.14), transparent);
  transform: skewX(-12deg);
  pointer-events: none;
}

.vending__shelf {
  position: relative;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  padding-bottom: 18px;
}

.vending__shelf::after {
  content: '';
  position: absolute;
  left: -10px;
  right: -10px;
  bottom: 10px;
  height: 6px;
  background: linear-gradient(180deg, #8c99a3, #5c6770);
  box-shadow: 0 3px 4px rgba(0, 0, 0, 0.4);
}

.vending__shelf-label {
  position: absolute;
  left: 0;
  bottom: -4px;
  font-size: 10px;
  letter-spacing: 0.1em;
  color: #c6d3dc;
}

.vending__slot {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  min-height: 92px;
  padding: 6px 2px 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  cursor: pointer;
  transition: background var(--transition-fast);
}

.vending__slot:hover,
.vending__slot:focus-visible {
  background: rgba(255, 255, 255, 0.06);
}

.vending__slot--selected {
  background: rgba(255, 223, 128, 0.16);
  outline: 2px solid #ffd76a;
}

.vending__product {
  display: grid;
  place-items: center;
  width: 54px;
  height: 44px;
  border-radius: 6px;
  font-size: 26px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.35);
  transition: transform var(--transition-normal);
}

.vending__slot--ticket .vending__product {
  background: linear-gradient(135deg, #fff2c2, #ffd36b);
  border: 2px dashed #d59c1d;
}

.vending__slot--coupon .vending__product {
  background: linear-gradient(135deg, #e3f6ff, #9fd6f0);
  border: 2px dashed #4c9fc4;
}

.vending__slot--sticker .vending__product {
  background: #ffffff;
  border-radius: 50%;
  width: 46px;
  border: 3px solid #ffffff;
  box-shadow: 0 0 0 2px #f3b9d3, 0 4px 6px rgba(0, 0, 0, 0.35);
}

.vending__slot--selected .vending__product {
  transform: translateY(-4px) rotate(-4deg);
}

.vending__coil {
  width: 44px;
  height: 10px;
  background: repeating-linear-gradient(90deg, #c9d2d8 0 3px, transparent 3px 7px);
  border-radius: 3px;
  opacity: 0.8;
}

.vending__tag {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 1px 6px;
  border-radius: 4px;
  background: #fdfdf6;
  font-size: 11px;
  font-weight: 800;
  line-height: 1.2;
  color: #3b3b3b;
}

.vending__tag small {
  font-size: 9px;
  font-weight: 500;
  color: #9a6b2b;
}

.vending__panel {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 10px 8px;
  border-radius: 12px;
  background: linear-gradient(180deg, #b52c37, #9e2430);
  box-shadow: inset 0 2px 6px rgba(0, 0, 0, 0.25);
}

.vending__display {
  display: block;
  min-height: 52px;
  padding: 6px;
  border-radius: 6px;
  background: #0f2a1c;
  box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.6);
  color: #7cf2a2;
  font-family: ui-monospace, 'SFMono-Regular', Menlo, monospace;
  font-size: 11px;
  line-height: 1.4;
  text-shadow: 0 0 6px rgba(124, 242, 162, 0.6);
  overflow-wrap: anywhere;
}

.vending__keypad {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 5px;
}

.vending__key {
  display: grid;
  place-items: center;
  height: 22px;
  border-radius: 5px;
  background: linear-gradient(180deg, #f5f5f5, #cfcfcf);
  box-shadow: 0 2px 0 #8a8a8a;
  font-size: 11px;
  font-weight: 800;
  color: #444;
}

.vending__coin-slot {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  margin-top: auto;
  padding: 8px 0;
  border-radius: 8px;
  background: linear-gradient(180deg, #d4d9dd, #9aa3a9);
  color: #3f474d;
  font-size: 10px;
}

.vending__coin-slit {
  width: 6px;
  height: 26px;
  border-radius: 3px;
  background: #1f2428;
  box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.8);
}

.vending__tray {
  margin-top: 12px;
  padding: 14px;
  border-radius: 10px;
  background: linear-gradient(180deg, #1c252c, #2d3a44);
  box-shadow: inset 0 6px 10px rgba(0, 0, 0, 0.6);
  text-align: center;
  font-size: var(--font-size-xs);
  letter-spacing: 0.2em;
  color: #8e9ba5;
}

.vending__feet {
  display: flex;
  justify-content: space-between;
  padding: 0 24px;
}

.vending__feet span {
  width: 34px;
  height: 10px;
  border-radius: 0 0 6px 6px;
  background: #5b1a20;
}

@media (prefers-reduced-motion: reduce) {
  .vending__product {
    transition: none;
  }
}
</style>
