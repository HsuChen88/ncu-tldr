import type { AdminPointEntry } from '@/api/points'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/client'
import PointsLedgerPanel from '../PointsLedgerPanel.vue'

const { listMock, revokeMock, creditMock } = vi.hoisted(() => ({
  listMock: vi.fn(),
  revokeMock: vi.fn(),
  creditMock: vi.fn(),
}))

vi.mock('@/api/points', () => ({ listPointLedger: listMock, revokePointEntry: revokeMock }))
vi.mock('@/api/adminModeration', () => ({ getUserCredit: creditMock }))

const USER = '6f1c2a3b-4d5e-4f60-8a7b-9c0d1e2f3a4b'

function entry(overrides: Partial<AdminPointEntry> = {}): AdminPointEntry {
  return {
    id: 7,
    amount: 20,
    reasonCode: 'review_specific',
    reviewId: 11,
    reviewVersion: 2,
    courseId: 5,
    courseTitle: '演算法',
    reversesEntryId: null,
    revokeSource: null,
    isRevoked: false,
    createdAt: '2026-12-01T00:00:00Z',
    userId: USER,
    userDisplayName: '小華',
    note: null,
    createdByUserId: null,
    ...overrides,
  }
}

describe('pointsLedgerPanel', () => {
  beforeEach(() => {
    listMock.mockReset().mockResolvedValue({ items: [entry()], total: 1 })
    revokeMock.mockReset().mockResolvedValue(entry({ id: 8, amount: -20, reversesEntryId: 7, revokeSource: 'admin' }))
    creditMock.mockReset().mockResolvedValue({ confirmedPenalties: 1, suggestedPenalties: 0, creditScore: 80, pointsBalance: 25 })
  })

  it('lists entries for all users without a credit summary', async () => {
    const wrapper = mount(PointsLedgerPanel)
    await flushPromises()
    expect(listMock).toHaveBeenCalledWith({ userId: undefined, limit: 25, offset: 0 })
    expect(creditMock).not.toHaveBeenCalled()
    const row = wrapper.get('[data-test="entry"]')
    expect(row.text()).toContain('+20')
    expect(row.text()).toContain('具體內容加分')
    expect(row.text()).toContain('有效')
    expect(row.text()).toContain('評論 #11（版本 2）')
  })

  it('shows the credit summary when filtered by user', async () => {
    const wrapper = mount(PointsLedgerPanel, { props: { userId: USER } })
    await flushPromises()
    expect(listMock).toHaveBeenCalledWith({ userId: USER, limit: 25, offset: 0 })
    const summary = wrapper.get('[data-test="credit-summary"]').text()
    expect(summary).toContain('25')
    expect(summary).toContain('80')
  })

  it('validates the user filter and emits it', async () => {
    const wrapper = mount(PointsLedgerPanel)
    await flushPromises()
    await wrapper.get('input').setValue('abc')
    await wrapper.get('form').trigger('submit')
    expect(wrapper.text()).toContain('請輸入完整的使用者 ID')
    expect(wrapper.emitted('update:userId')).toBeUndefined()

    await wrapper.get('input').setValue(USER)
    await wrapper.get('form').trigger('submit')
    expect(wrapper.emitted('update:userId')?.[0]).toEqual([USER])
  })

  it('filters by the user of an entry', async () => {
    const wrapper = mount(PointsLedgerPanel)
    await flushPromises()
    await wrapper.get('.entry__link').trigger('click')
    expect(wrapper.emitted('update:userId')?.[0]).toEqual([USER])
  })

  it('requires a reason and revokes a live grant', async () => {
    const wrapper = mount(PointsLedgerPanel)
    await flushPromises()
    await wrapper.get('[data-action="revoke"]').trigger('click')
    await wrapper.get('.entry__confirm').trigger('submit')
    expect(wrapper.text()).toContain('請填寫撤銷原因')
    expect(revokeMock).not.toHaveBeenCalled()

    await wrapper.get('textarea').setValue('  灌水  ')
    await wrapper.get('.entry__confirm').trigger('submit')
    await flushPromises()
    expect(revokeMock).toHaveBeenCalledWith(7, '灌水')
    expect(wrapper.text()).toContain('積分紀錄 #7 已撤銷')
    expect(listMock).toHaveBeenCalledTimes(2)
  })

  it('offers no revoke on reversals or revoked grants', async () => {
    listMock.mockResolvedValue({
      items: [
        entry({ id: 1, isRevoked: true }),
        entry({ id: 2, amount: -20, reversesEntryId: 1, revokeSource: 'system' }),
      ],
      total: 2,
    })
    const wrapper = mount(PointsLedgerPanel)
    await flushPromises()
    expect(wrapper.find('[data-action="revoke"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('已撤銷')
    expect(wrapper.text()).toContain('系統收回')
    expect(wrapper.text()).toContain('撤銷 #1')
  })

  it('reloads on a 409 conflict', async () => {
    revokeMock.mockRejectedValue(new ApiError('conflict', 409))
    const wrapper = mount(PointsLedgerPanel)
    await flushPromises()
    await wrapper.get('[data-action="revoke"]').trigger('click')
    await wrapper.get('textarea').setValue('x')
    await wrapper.get('.entry__confirm').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('這筆積分已被撤銷')
    expect(listMock).toHaveBeenCalledTimes(2)
  })
})
