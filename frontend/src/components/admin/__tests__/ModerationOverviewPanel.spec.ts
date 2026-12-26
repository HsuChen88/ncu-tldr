import type { ModerationStats } from '@/api/adminModeration'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ModerationOverviewPanel from '../ModerationOverviewPanel.vue'

const { statsMock } = vi.hoisted(() => ({ statsMock: vi.fn() }))

vi.mock('@/api/adminModeration', () => ({ getModerationStats: statsMock }))

function makeStats(days = 14): ModerationStats {
  return {
    days,
    reviewStatusCounts: { pending: 3, accepted: 40, collapsed: 5, needsReview: 7, notRequired: 1 },
    jobStatusCounts: { pending: 0, running: 0, succeeded: 10, failed: 2, superseded: 0 },
    creditSuggestionCounts: { suggested: 4, confirmed: 1, rejected: 0, revoked: 0 },
    window: {
      jobsFinished: 12,
      succeeded: 10,
      failed: 2,
      retriedJobs: 3,
      avgDurationMs: 2500,
      promptTokens: 100,
      completionTokens: 50,
      estimatedCostUsd: 0.1234,
      manualDecisions: 1,
    },
    totals: { jobsFinished: 99, promptTokens: 1000, estimatedCostUsd: 1.5 },
    daily: Array.from({ length: days }, (_, i) => ({
      date: `2026-12-${String(i + 1).padStart(2, '0')}`,
      accepted: i === 0 ? 3 : 0,
      collapsed: 0,
      needsReview: 0,
      failed: 0,
      estimatedCostUsd: 0,
    })),
    errorCodes: [{ code: 'jev_timeout', count: 2 }],
    versions: [{ modelVersion: 'jev-1.16.0', ruleVersion: 'r1', questionSetVersion: 'q2', count: 10 }],
  }
}

describe('moderationOverviewPanel', () => {
  beforeEach(() => {
    statsMock.mockReset().mockImplementation(async (days: number) => makeStats(days))
  })

  it('renders counts, tables and one chart group per day, including zero days', async () => {
    const wrapper = mount(ModerationOverviewPanel)
    await flushPromises()

    expect(statsMock).toHaveBeenCalledWith(14)
    expect(wrapper.get('[data-card="needs_review"]').text()).toContain('7')
    expect(wrapper.get('[data-card="collapsed"]').text()).toContain('5')
    expect(wrapper.get('[data-card="suggested"]').text()).toContain('4')
    expect(wrapper.text()).toContain('2.5 秒')
    expect(wrapper.text()).toContain('US$0.1234')
    expect(wrapper.text()).toContain('jev_timeout')
    expect(wrapper.text()).toContain('jev-1.16.0')

    const days = wrapper.findAll('.chart__day')
    expect(days).toHaveLength(14)
    const zeroDay = days[5]!.findAll('rect.chart__bar')
    expect(zeroDay).toHaveLength(4)
    expect(zeroDay.every(rect => rect.attributes('height') === '0')).toBe(true)
  })

  it('draws the chart at a fixed pixel height with a labelled y-axis', async () => {
    const wrapper = mount(ModerationOverviewPanel)
    await flushPromises()

    const svg = wrapper.get('svg.chart__svg')
    expect(svg.attributes('height')).toBe('220')
    expect(svg.attributes('viewBox')).toBeUndefined()
    const axisLabels = wrapper.findAll('.chart__axis text').map(t => t.text())
    expect(axisLabels).toContain('0')
    expect(axisLabels.length).toBeGreaterThanOrEqual(2)
    expect(wrapper.findAll('.chart__total').length).toBeGreaterThan(0)
  })

  it('refetches when the day range changes', async () => {
    const wrapper = mount(ModerationOverviewPanel)
    await flushPromises()
    await wrapper.get('select').setValue(7)
    await flushPromises()

    expect(statsMock).toHaveBeenLastCalledWith(7)
    expect(wrapper.findAll('.chart__day')).toHaveLength(7)
  })

  it('emits navigation from the linked cards', async () => {
    const wrapper = mount(ModerationOverviewPanel)
    await flushPromises()

    await wrapper.get('[data-card="needs_review"]').trigger('click')
    await wrapper.get('[data-card="collapsed"]').trigger('click')
    await wrapper.get('[data-card="suggested"]').trigger('click')

    expect(wrapper.emitted('open')).toEqual([
      ['reviews', 'needs_review'],
      ['reviews', 'collapsed'],
      ['credits', 'suggested'],
    ])
  })

  it('shows an error state when stats fail to load', async () => {
    statsMock.mockRejectedValue(new Error('boom'))
    const wrapper = mount(ModerationOverviewPanel)
    await flushPromises()
    expect(wrapper.text()).toContain('無法載入統計資料')
  })
})
