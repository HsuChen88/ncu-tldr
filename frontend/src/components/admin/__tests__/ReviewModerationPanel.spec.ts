import type { ReviewModerationItem } from '@/api/adminModeration'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/client'
import ReviewModerationPanel from '../ReviewModerationPanel.vue'

const { listMock, decideMock, historyMock } = vi.hoisted(() => ({
  listMock: vi.fn(),
  decideMock: vi.fn(),
  historyMock: vi.fn(),
}))

vi.mock('@/api/adminModeration', () => ({
  listReviewModeration: listMock,
  decideReviewModeration: decideMock,
  getReviewHistory: historyMock,
}))

function item(overrides: Partial<ReviewModerationItem> = {}): ReviewModerationItem {
  return {
    reviewId: 11,
    courseId: 5,
    courseTitle: '資料結構',
    userId: 'u1',
    userDisplayName: '小明',
    version: 3,
    status: 'needs_review',
    reasons: ['flag:no_substance', 'uncertain:course_related_info'],
    moderatedVersion: 3,
    moderatedAt: null,
    semester: '114-1',
    content: '很水',
    latestJob: {
      id: 1,
      reviewVersion: 3,
      status: 'succeeded',
      attempts: 1,
      outcome: 'needs_review',
      reasons: null,
      judgments: {
        comprehensible_substantive: { answer: 'no', confidence: 0.9, reason: 'x' },
        course_related_info: { answer: 'unknown', confidence: 0.4, reason: 'y' },
      },
      errorCode: null,
      modelVersion: null,
      questionSetVersion: null,
      ruleVersion: null,
      finishedAt: null,
      createdAt: '2026-12-01T00:00:00Z',
      startedAt: null,
      durationMs: null,
      promptTokens: null,
      completionTokens: null,
      estimatedCostUsd: null,
    },
    revokedSuggestionIds: [],
    rejectedSuggestionIds: [],
    createdAt: '2026-12-01T00:00:00Z',
    updatedAt: '2026-12-02T00:00:00Z',
    ...overrides,
  }
}

function mountPanel(status = 'needs_review') {
  return mount(ReviewModerationPanel, { props: { status: status as 'needs_review' } })
}

describe('reviewModerationPanel', () => {
  beforeEach(() => {
    listMock.mockReset().mockResolvedValue({ items: [item()], total: 1 })
    decideMock.mockReset()
    historyMock.mockReset()
  })

  it('lists reviews with translated reason chips and judgments', async () => {
    const wrapper = mountPanel()
    await flushPromises()

    expect(listMock).toHaveBeenCalledWith(expect.objectContaining({ status: 'needs_review', offset: 0 }))
    const text = wrapper.text()
    expect(text).toContain('資料結構')
    expect(text).toContain('待複核')
    expect(text).toContain('無實質內容')
    expect(text).toContain('不確定：含課程資訊')
    expect(text).toContain('可理解且有實質內容')
    expect(text).toContain('無法判定')
    const bars = wrapper.findAll('.judgment__bar')
    expect(bars[0]!.attributes('aria-label')).toBe('信心 90%')
  })

  it('shows the empty state', async () => {
    listMock.mockResolvedValue({ items: [], total: 0 })
    const wrapper = mountPanel()
    await flushPromises()
    expect(wrapper.text()).toContain('目前沒有符合條件的評論')
  })

  it('shows the error state', async () => {
    listMock.mockRejectedValue(new Error('x'))
    const wrapper = mountPanel()
    await flushPromises()
    expect(wrapper.text()).toContain('無法載入評論列表')
  })

  it('asks for inline confirmation, sends reviewVersion and reports revoked and rejected counts', async () => {
    decideMock.mockResolvedValue(item({ status: 'accepted', revokedSuggestionIds: [1, 2], rejectedSuggestionIds: [3] }))
    const wrapper = mountPanel()
    await flushPromises()

    await wrapper.get('[data-action="accepted"]').trigger('click')
    expect(decideMock).not.toHaveBeenCalled()
    await wrapper.get('.review__confirm textarea').setValue('沒問題')
    await wrapper.get('.review__confirm').trigger('submit')
    await flushPromises()

    expect(decideMock).toHaveBeenCalledWith(11, { status: 'accepted', reviewVersion: 3, note: '沒問題' })
    expect(wrapper.text()).toContain('撤銷 2 筆、駁回 1 筆扣分建議')
    expect(listMock).toHaveBeenCalledTimes(2)
  })

  it('can cancel the inline confirmation', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    await wrapper.get('[data-action="collapsed"]').trigger('click')
    await wrapper.get('[data-action="cancel"]').trigger('click')
    expect(wrapper.find('.review__confirm').exists()).toBe(false)
    expect(decideMock).not.toHaveBeenCalled()
  })

  it('handles a 409 by showing a refresh message and reloading', async () => {
    decideMock.mockRejectedValue(new ApiError('stale', 409))
    const wrapper = mountPanel()
    await flushPromises()

    await wrapper.get('[data-action="collapsed"]').trigger('click')
    await wrapper.get('.review__confirm').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toContain('評論已更新，請重新整理')
    expect(listMock).toHaveBeenCalledTimes(2)
  })

  it('does not offer decisions for pending reviews', async () => {
    listMock.mockResolvedValue({ items: [item({ status: 'pending' })], total: 1 })
    const wrapper = mountPanel('pending')
    await flushPromises()
    expect(wrapper.find('[data-action="accepted"]').exists()).toBe(false)
    expect(wrapper.find('[data-action="history"]').exists()).toBe(true)
  })

  it('emits status changes from the filter and passes the course id', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    await wrapper.get('select').setValue('collapsed')
    expect(wrapper.emitted('update:status')![0]).toEqual(['collapsed'])

    await wrapper.get('input[aria-label="課程 ID 篩選"]').setValue('5')
    await flushPromises()
    expect(listMock).toHaveBeenLastCalledWith(expect.objectContaining({ courseId: 5 }))
  })

  it('opens the history drawer', async () => {
    historyMock.mockResolvedValue({ review: item(), jobs: [], actions: [], creditSuggestions: [] })
    const wrapper = mountPanel()
    await flushPromises()
    await wrapper.get('[data-action="history"]').trigger('click')
    await flushPromises()

    expect(historyMock).toHaveBeenCalledWith(11)
    expect(document.body.querySelector('[role="dialog"]')?.textContent).toContain('詳細紀錄 #11')
    wrapper.unmount()
  })
})
