import type { CreditSuggestion } from '@/api/adminModeration'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/client'
import CreditSuggestionsPanel from '../CreditSuggestionsPanel.vue'

const { listMock, confirmMock, rejectMock, revokeMock } = vi.hoisted(() => ({
  listMock: vi.fn(),
  confirmMock: vi.fn(),
  rejectMock: vi.fn(),
  revokeMock: vi.fn(),
}))

vi.mock('@/api/adminModeration', () => ({
  listCreditSuggestions: listMock,
  confirmCreditSuggestion: confirmMock,
  rejectCreditSuggestion: rejectMock,
  revokeCreditSuggestion: revokeMock,
}))

function suggestion(overrides: Partial<CreditSuggestion> = {}): CreditSuggestion {
  return {
    id: 21,
    userId: 'u1',
    userDisplayName: '小華',
    reviewId: 11,
    reviewVersion: 2,
    courseId: 5,
    courseTitle: '演算法',
    reviewContent: '亂寫的評論',
    reasonCodes: ['flag:emotion_only'],
    status: 'suggested',
    decidedByUserId: null,
    decidedAt: null,
    decisionNote: null,
    revokedByUserId: null,
    revokedAt: null,
    revokeReason: null,
    createdAt: '2026-12-01T00:00:00Z',
    ...overrides,
  }
}

function mountPanel(status = 'suggested') {
  return mount(CreditSuggestionsPanel, { props: { status: status as 'suggested' } })
}

describe('creditSuggestionsPanel', () => {
  beforeEach(() => {
    listMock.mockReset().mockResolvedValue({ items: [suggestion()], total: 1 })
    confirmMock.mockReset().mockResolvedValue(suggestion({ status: 'confirmed' }))
    rejectMock.mockReset().mockResolvedValue(suggestion({ status: 'rejected' }))
    revokeMock.mockReset().mockResolvedValue(suggestion({ status: 'revoked' }))
  })

  it('lists suggestions with translated chips', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const text = wrapper.text()
    expect(text).toContain('小華')
    expect(text).toContain('演算法')
    expect(text).toContain('亂寫的評論')
    expect(text).toContain('只有情緒')
  })

  it('shows empty and error states', async () => {
    listMock.mockResolvedValueOnce({ items: [], total: 0 })
    const empty = mountPanel()
    await flushPromises()
    expect(empty.text()).toContain('目前沒有符合條件的扣分建議')

    listMock.mockRejectedValueOnce(new Error('x'))
    const failed = mountPanel()
    await flushPromises()
    expect(failed.text()).toContain('無法載入扣分建議')
  })

  it('confirms with an inline step and optional note', async () => {
    const wrapper = mountPanel()
    await flushPromises()

    await wrapper.get('[data-action="confirm"]').trigger('click')
    expect(confirmMock).not.toHaveBeenCalled()
    await wrapper.get('.credit__confirm textarea').setValue('屬實')
    await wrapper.get('.credit__confirm').trigger('submit')
    await flushPromises()

    expect(confirmMock).toHaveBeenCalledWith(21, '屬實')
    expect(wrapper.text()).toContain('已確認')
    expect(listMock).toHaveBeenCalledTimes(2)
  })

  it('rejects without a note', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    await wrapper.get('[data-action="reject"]').trigger('click')
    await wrapper.get('.credit__confirm').trigger('submit')
    await flushPromises()
    expect(rejectMock).toHaveBeenCalledWith(21, null)
  })

  it('requires a reason to revoke', async () => {
    listMock.mockResolvedValue({ items: [suggestion({ status: 'confirmed' })], total: 1 })
    const wrapper = mountPanel('confirmed')
    await flushPromises()

    expect(wrapper.find('[data-action="confirm"]').exists()).toBe(false)
    await wrapper.get('[data-action="revoke"]').trigger('click')
    await wrapper.get('.credit__confirm').trigger('submit')
    await flushPromises()
    expect(revokeMock).not.toHaveBeenCalled()
    expect(wrapper.get('.credit__error').text()).toContain('請填寫撤銷原因')

    await wrapper.get('.credit__confirm textarea').setValue('誤判')
    await wrapper.get('.credit__confirm').trigger('submit')
    await flushPromises()
    expect(revokeMock).toHaveBeenCalledWith(21, '誤判')
  })

  it('handles a 409 by showing a refresh message and reloading', async () => {
    confirmMock.mockRejectedValue(new ApiError('stale', 409))
    const wrapper = mountPanel()
    await flushPromises()
    await wrapper.get('[data-action="confirm"]').trigger('click')
    await wrapper.get('.credit__confirm').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toContain('扣分建議已更新，請重新整理')
    expect(listMock).toHaveBeenCalledTimes(2)
  })

  it('asks to open the user points ledger', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    await wrapper.get('[data-action="open-user"]').trigger('click')
    expect(wrapper.emitted('openUser')?.[0]).toEqual(['u1'])
  })
})
