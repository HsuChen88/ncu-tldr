<script setup lang="ts">
import type { ModerationStats } from '@/api/adminModeration'
import { useElementSize } from '@vueuse/core'
import { computed, onMounted, ref, watch } from 'vue'
import { getModerationStats } from '@/api/adminModeration'
import { reasonLabel } from '@/utils/moderationLabels'

const emit = defineEmits<{
  open: [tab: 'reviews' | 'credits', status: string]
}>()

const DAY_OPTIONS = [7, 14, 30]
const SERIES = [
  { key: 'accepted', label: '通過', color: 'var(--color-accent-secondary)', pattern: '' },
  { key: 'collapsed', label: '收合', color: 'var(--color-star-filled)', pattern: 'hatch' },
  { key: 'needsReview', label: '待複核', color: 'var(--color-accent-primary)', pattern: 'dots' },
  { key: 'failed', label: '失敗', color: 'var(--color-error)', pattern: 'cross' },
] as const

// The chart is drawn in real pixels (no viewBox scaling) so text stays readable at any page width.
const CHART_HEIGHT = 220
const MARGIN = { top: 18, right: 8, bottom: 24, left: 34 }
const PLOT_H = CHART_HEIGHT - MARGIN.top - MARGIN.bottom
const FALLBACK_WIDTH = 600
const TICK_LABEL_WIDTH = 44
const TOTAL_LABEL_WIDTH = 22

const chartRef = ref<HTMLElement | null>(null)
const { width: measuredWidth } = useElementSize(chartRef)
const chartWidth = computed(() => Math.max(measuredWidth.value || FALLBACK_WIDTH, 280))
const plotW = computed(() => chartWidth.value - MARGIN.left - MARGIN.right)

const days = ref(14)
const stats = ref<ModerationStats | null>(null)
const isLoading = ref(false)
const loadFailed = ref(false)

const maxTotal = computed(() => Math.max(1, ...(stats.value?.daily ?? []).map(d => d.accepted + d.collapsed + d.needsReview + d.failed)))

const yTicks = computed(() => {
  const max = maxTotal.value
  const values = max >= 4 ? [0, Math.round(max / 2), max] : Array.from({ length: max + 1 }, (_, i) => i)
  return Array.from(new Set(values), value => ({ value, y: MARGIN.top + PLOT_H - (value / max) * PLOT_H }))
})

const bars = computed(() => {
  const daily = stats.value?.daily ?? []
  const max = maxTotal.value
  const slot = plotW.value / Math.max(1, daily.length)
  const tickStep = Math.max(1, Math.ceil(TICK_LABEL_WIDTH / slot))
  return daily.map((day, index) => {
    let y = MARGIN.top + PLOT_H
    const segments = SERIES.map((series) => {
      const value = day[series.key]
      const height = (value / max) * PLOT_H
      y -= height
      return { ...series, value, y, height }
    })
    const total = segments.reduce((sum, s) => sum + s.value, 0)
    return {
      day,
      x: MARGIN.left + index * slot + slot * 0.15,
      width: slot * 0.7,
      cx: MARGIN.left + index * slot + slot / 2,
      topY: y,
      segments,
      total,
      showTick: index % tickStep === 0,
      showTotal: total > 0 && slot >= TOTAL_LABEL_WIDTH,
    }
  })
})

function formatDuration(ms: number | null | undefined): string {
  if (ms === null || ms === undefined)
    return '—'
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} 秒` : `${Math.round(ms)} 毫秒`
}

function formatCost(value: number | null | undefined): string {
  return `US$${(value ?? 0).toFixed(4)}`
}

function shortDate(date: string): string {
  return date.slice(5)
}

async function load(): Promise<void> {
  isLoading.value = true
  loadFailed.value = false
  try {
    stats.value = await getModerationStats(days.value)
  }
  catch {
    loadFailed.value = true
    stats.value = null
  }
  finally {
    isLoading.value = false
  }
}

watch(days, load)
onMounted(load)
</script>

<template>
  <section class="overview" aria-label="審查總覽">
    <div class="overview__toolbar">
      <label class="overview__field">
        統計區間
        <select v-model.number="days" aria-label="統計區間">
          <option v-for="option in DAY_OPTIONS" :key="option" :value="option">
            近 {{ option }} 日
          </option>
        </select>
      </label>
      <button type="button" class="overview__button" :disabled="isLoading" @click="load">
        {{ isLoading ? '載入中...' : '重新整理' }}
      </button>
    </div>

    <p v-if="loadFailed" class="overview__state" role="alert">
      無法載入統計資料。
    </p>
    <p v-else-if="isLoading && !stats" class="overview__state">
      載入中...
    </p>

    <template v-if="stats">
      <ul class="overview__cards" aria-label="目前狀態">
        <li>
          <button type="button" class="card card--link" data-card="needs_review" @click="emit('open', 'reviews', 'needs_review')">
            <span class="card__label">待複核</span>
            <span class="card__value">{{ stats.reviewStatusCounts.needsReview }}</span>
            <span class="card__hint">前往處理 →</span>
          </button>
        </li>
        <li>
          <button type="button" class="card card--link" data-card="collapsed" @click="emit('open', 'reviews', 'collapsed')">
            <span class="card__label">已收合</span>
            <span class="card__value">{{ stats.reviewStatusCounts.collapsed }}</span>
            <span class="card__hint">前往檢視 →</span>
          </button>
        </li>
        <li>
          <button type="button" class="card card--link" data-card="suggested" @click="emit('open', 'credits', 'suggested')">
            <span class="card__label">待確認扣分</span>
            <span class="card__value">{{ stats.creditSuggestionCounts.suggested }}</span>
            <span class="card__hint">前往處理 →</span>
          </button>
        </li>
        <li class="card">
          <span class="card__label">待審</span>
          <span class="card__value">{{ stats.reviewStatusCounts.pending }}</span>
        </li>
        <li class="card">
          <span class="card__label">已通過</span>
          <span class="card__value">{{ stats.reviewStatusCounts.accepted }}</span>
        </li>
      </ul>

      <h3 class="overview__heading">
        近 {{ stats.days }} 日審核
      </h3>
      <ul class="overview__cards" aria-label="區間統計">
        <li class="card">
          <span class="card__label">處理數</span>
          <span class="card__value">{{ stats.window.jobsFinished }}</span>
        </li>
        <li class="card">
          <span class="card__label">失敗數</span>
          <span class="card__value">{{ stats.window.failed }}</span>
        </li>
        <li class="card">
          <span class="card__label">重試數</span>
          <span class="card__value">{{ stats.window.retriedJobs }}</span>
        </li>
        <li class="card">
          <span class="card__label">平均耗時</span>
          <span class="card__value card__value--text">{{ formatDuration(stats.window.avgDurationMs) }}</span>
        </li>
        <li class="card">
          <span class="card__label">成本</span>
          <span class="card__value card__value--text">{{ formatCost(stats.window.estimatedCostUsd) }}</span>
          <span class="card__hint">累計 {{ formatCost(stats.totals.estimatedCostUsd) }}</span>
        </li>
      </ul>

      <figure class="chart">
        <figcaption class="overview__heading">
          每日審核結果
        </figcaption>
        <ul class="chart__legend" aria-label="圖例">
          <li v-for="series in SERIES" :key="series.key">
            <svg width="14" height="14" aria-hidden="true">
              <rect width="14" height="14" :fill="series.color" />
              <rect v-if="series.pattern" width="14" height="14" :fill="`url(#pattern-${series.pattern})`" />
            </svg>
            {{ series.label }}
          </li>
        </ul>
        <div ref="chartRef" class="chart__box">
          <svg
            class="chart__svg"
            :width="chartWidth"
            :height="CHART_HEIGHT"
            role="img"
            :aria-label="`近 ${stats.days} 日每日審核結果長條圖`"
          >
            <defs>
              <pattern id="pattern-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                <line x1="0" y1="0" x2="0" y2="6" stroke="#fff" stroke-width="2" />
              </pattern>
              <pattern id="pattern-dots" width="6" height="6" patternUnits="userSpaceOnUse">
                <circle cx="3" cy="3" r="1.2" fill="#fff" />
              </pattern>
              <pattern id="pattern-cross" width="6" height="6" patternUnits="userSpaceOnUse">
                <path d="M0 0L6 6M6 0L0 6" stroke="#fff" stroke-width="1" />
              </pattern>
            </defs>
            <g class="chart__axis" aria-hidden="true">
              <template v-for="tick in yTicks" :key="tick.value">
                <line
                  :x1="MARGIN.left"
                  :y1="tick.y"
                  :x2="MARGIN.left + plotW"
                  :y2="tick.y"
                  :stroke="tick.value === 0 ? 'var(--color-text-muted)' : 'var(--color-background-alt)'"
                  stroke-width="1"
                />
                <text :x="MARGIN.left - 6" :y="tick.y + 4" text-anchor="end" class="chart__tick">
                  {{ tick.value }}
                </text>
              </template>
            </g>
            <g v-for="bar in bars" :key="bar.day.date" class="chart__day" :data-date="bar.day.date">
              <title>{{ bar.day.date }}：共 {{ bar.total }} 筆</title>
              <template v-for="segment in bar.segments" :key="segment.key">
                <rect
                  class="chart__bar"
                  :x="bar.x"
                  :y="segment.y"
                  :width="bar.width"
                  :height="segment.height"
                  :fill="segment.color"
                />
                <rect
                  v-if="segment.pattern && segment.height > 0"
                  :x="bar.x"
                  :y="segment.y"
                  :width="bar.width"
                  :height="segment.height"
                  :fill="`url(#pattern-${segment.pattern})`"
                />
              </template>
              <text v-if="bar.showTotal" :x="bar.cx" :y="bar.topY - 4" text-anchor="middle" class="chart__total">
                {{ bar.total }}
              </text>
              <text
                v-if="bar.showTick"
                :x="bar.cx"
                :y="CHART_HEIGHT - 8"
                text-anchor="middle"
                class="chart__tick"
              >
                {{ shortDate(bar.day.date) }}
              </text>
            </g>
          </svg>
        </div>
        <table class="sr-only">
          <caption>每日審核結果</caption>
          <thead>
            <tr>
              <th scope="col">
                日期
              </th>
              <th v-for="series in SERIES" :key="series.key" scope="col">
                {{ series.label }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="day in stats.daily" :key="day.date">
              <th scope="row">
                {{ day.date }}
              </th>
              <td v-for="series in SERIES" :key="series.key">
                {{ day[series.key] }}
              </td>
            </tr>
          </tbody>
        </table>
      </figure>

      <div class="overview__tables">
        <section>
          <h3 class="overview__heading">
            錯誤代碼
          </h3>
          <p v-if="stats.errorCodes.length === 0" class="overview__state">
            區間內沒有錯誤。
          </p>
          <div v-else class="table-wrap">
            <table class="table">
              <thead>
                <tr>
                  <th scope="col">
                    代碼
                  </th>
                  <th scope="col">
                    次數
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in stats.errorCodes" :key="item.code">
                  <td>
                    <code>{{ item.code }}</code>
                    <span class="table__hint">{{ reasonLabel(`moderation_failed:${item.code}`) }}</span>
                  </td>
                  <td>{{ item.count }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section>
          <h3 class="overview__heading">
            模型與規則版本
          </h3>
          <p v-if="stats.versions.length === 0" class="overview__state">
            區間內沒有成功的審核。
          </p>
          <div v-else class="table-wrap">
            <table class="table">
              <thead>
                <tr>
                  <th scope="col">
                    模型
                  </th>
                  <th scope="col">
                    規則
                  </th>
                  <th scope="col">
                    題組
                  </th>
                  <th scope="col">
                    筆數
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(item, index) in stats.versions" :key="index">
                  <td>{{ item.modelVersion ?? '—' }}</td>
                  <td>{{ item.ruleVersion ?? '—' }}</td>
                  <td>{{ item.questionSetVersion ?? '—' }}</td>
                  <td>{{ item.count }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </template>
  </section>
</template>

<style scoped>
.overview__toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-sm);
  align-items: center;
  margin-bottom: var(--spacing-md);
}

.overview__field {
  display: flex;
  gap: var(--spacing-sm);
  align-items: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.overview__field select,
.overview__button {
  height: 38px;
  padding: 0 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.overview__state {
  padding: var(--spacing-md);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.overview__heading {
  margin: var(--spacing-lg) 0 var(--spacing-sm);
  font-size: var(--font-size-md);
  font-weight: 700;
  color: var(--color-text-primary);
}

.overview__cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: var(--spacing-sm);
  margin: 0;
  padding: 0;
  list-style: none;
}

.card {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
  padding: var(--spacing-md);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-background-alt);
  background: var(--color-surface);
  text-align: left;
  box-shadow: var(--shadow-sm);
}

.card--link {
  cursor: pointer;
  transition: border-color var(--transition-fast);
}

.card--link:hover,
.card--link:focus-visible {
  border-color: var(--color-accent-primary);
}

.card__label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.card__value {
  font-size: var(--font-size-2xl);
  font-weight: 800;
  color: var(--color-text-primary);
}

.card__value--text {
  font-size: var(--font-size-lg);
  padding-block: 6px;
}

.card__hint {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.chart {
  margin: 0;
}

.chart__legend {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-md);
  margin: 0 0 var(--spacing-sm);
  padding: 0;
  list-style: none;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.chart__legend li {
  display: flex;
  gap: 6px;
  align-items: center;
}

.chart__box {
  width: 100%;
  border-radius: var(--radius-md);
  background: var(--color-surface);
}

.chart__svg {
  display: block;
  max-width: 100%;
}

.chart__tick,
.chart__total {
  font-size: 11px;
}

.chart__tick {
  fill: var(--color-text-muted);
}

.chart__total {
  font-weight: 600;
  fill: var(--color-text-secondary);
}

.overview__tables {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: var(--spacing-lg);
}

.table-wrap {
  overflow-x: auto;
}

.table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--font-size-sm);
}

.table th,
.table td {
  padding: 8px 10px;
  border-bottom: 1px solid var(--color-background-alt);
  text-align: left;
}

.table__hint {
  margin-left: var(--spacing-sm);
  color: var(--color-text-muted);
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
</style>
