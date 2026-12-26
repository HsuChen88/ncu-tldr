import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/client'
import ReviewHistoryPanel from '../ReviewHistoryPanel.vue'

const { historyMock } = vi.hoisted(() => ({ historyMock: vi.fn() }))

vi.mock('@/api/adminModeration', () => ({ getReviewHistory: historyMock }))

const job = {
  id: 7,
  reviewVersion: 2,
  status: 'failed',
  attempts: 3,
  outcome: null,
  reasons: ['moderation_failed:jev_timeout'],
  judgments: null,
  errorCode: 'jev_timeout',
  modelVersion: 'jev-1',
  questionSetVersion: 'q',
  ruleVersion: 'r',
  finishedAt: '2026-12-01T00:10:00Z',
  createdAt: '2026-12-01T00:00:00Z',
  startedAt: null,
  durationMs: 1500,
  promptTokens: 10,
  completionTokens: 5,
  estimatedCostUsd: 0.001,
}

describe('reviewHistoryPanel', () => {
  beforeEach(() => {
    historyMock.mockReset()
  })

  it('renders jobs, actions and credit suggestions', async () => {
    historyMock.mockResolvedValue({
      review: { courseTitle: '資料結構', semester: '114-1', status: 'collapsed', version: 2 },
      jobs: [job],
      actions: [{ id: 1, reviewVersion: 2, jobId: null, actorUserId: null, actorDisplayName: '管理員', fromStatus: 'collapsed', toStatus: 'accepted', note: '誤判', createdAt: '2026-12-02T00:00:00Z' }],
      creditSuggestions: [{ id: 4, status: 'revoked', reviewVersion: 2, reasonCodes: ['flag:no_substance'], createdAt: '2026-12-01T00:00:00Z', decisionNote: null, revokeReason: '人工通過' }],
    })
    const wrapper = mount(ReviewHistoryPanel, { props: { reviewId: 9 } })
    await flushPromises()

    const text = wrapper.text()
    expect(text).toContain('AI 審核紀錄')
    expect(text).toContain('審核失敗（jev_timeout）')
    expect(text).toContain('jev_timeout')
    expect(text).toContain('1.5 秒')
    expect(text).toContain('已收合 → 已通過')
    expect(text).toContain('誤判')
    expect(text).toContain('已撤銷')
    expect(text).toContain('撤銷原因：人工通過')
  })

  it('shows not found for 404 and emits close', async () => {
    historyMock.mockRejectedValue(new ApiError('nope', 404))
    const wrapper = mount(ReviewHistoryPanel, { props: { reviewId: 9 } })
    await flushPromises()
    expect(wrapper.text()).toContain('找不到這則評論')
    await wrapper.get('.history__close').trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(1)
  })
})
