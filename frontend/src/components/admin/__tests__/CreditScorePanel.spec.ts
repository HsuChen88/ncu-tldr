import type { CreditEntry, CreditUser } from '@/api/adminCredit'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/client'
import CreditScorePanel from '../CreditScorePanel.vue'

const mocks = vi.hoisted(() => ({
  listUsers: vi.fn(),
  getUser: vi.fn(),
  adjust: vi.fn(),
  listLedger: vi.fn(),
  revoke: vi.fn(),
}))

vi.mock('@/api/adminCredit', () => ({
  CREDIT_SCORE_MAX: 100,
  listCreditUsers: mocks.listUsers,
  getCreditUser: mocks.getUser,
  adjustCredit: mocks.adjust,
  listCreditLedger: mocks.listLedger,
  revokeCreditEntry: mocks.revoke,
}))

const USER = '6f1c2a3b-4d5e-4f60-8a7b-9c0d1e2f3a4b'

function user(overrides: Partial<CreditUser> = {}): CreditUser {
  return {
    userId: USER,
    displayName: '小華',
    email: 'student@example.test',
    isActive: true,
    creditScore: 40,
    confirmedPenalties: 3,
    suggestedPenalties: 1,
    lastChangedAt: '2026-12-01T00:00:00Z',
    createdAt: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

function entry(overrides: Partial<CreditEntry> = {}): CreditEntry {
  return {
    id: 9,
    userId: USER,
    userDisplayName: '小華',
    reasonCode: 'admin_adjustment',
    requestedDelta: -10,
    appliedDelta: -10,
    scoreAfter: 40,
    suggestionId: null,
    reviewId: null,
    reversesEntryId: null,
    isReversed: false,
    note: '洗版',
    createdByUserId: 'a',
    createdByDisplayName: '管理員',
    createdAt: '2026-12-01T00:00:00Z',
    ...overrides,
  }
}

describe('creditScorePanel', () => {
  beforeEach(() => {
    mocks.listUsers.mockReset().mockResolvedValue({ items: [user(), user({ userId: 'u-2', displayName: '阿明', creditScore: 100, confirmedPenalties: 0, suggestedPenalties: 0 })], total: 2 })
    mocks.getUser.mockReset().mockResolvedValue(user())
    mocks.listLedger.mockReset().mockResolvedValue({ items: [entry()], total: 1 })
    mocks.adjust.mockReset()
    mocks.revoke.mockReset()
  })

  it('lists users lowest first with email and penalty counts, and all records without a selection', async () => {
    const wrapper = mount(CreditScorePanel)
    await flushPromises()
    expect(mocks.listUsers).toHaveBeenCalledWith({ q: undefined, limit: 20, offset: 0 })
    expect(mocks.listLedger).toHaveBeenCalledWith({ userId: undefined, limit: 20, offset: 0 })
    expect(mocks.getUser).not.toHaveBeenCalled()
    const rows = wrapper.findAll('[data-test="user-row"]')
    expect(rows[0]!.text()).toContain('40')
    expect(rows[0]!.text()).toContain('student@example.test')
    expect(rows[0]!.text()).toContain('扣分 3 筆 · 待確認 1 筆')
    expect(rows[1]!.text()).not.toContain('扣分')
    expect(wrapper.text()).toContain('全部使用者的信用紀錄')
    expect(wrapper.find('[data-test="profile"]').exists()).toBe(false)
  })

  it('searches by the trimmed query and selects a user', async () => {
    const wrapper = mount(CreditScorePanel)
    await flushPromises()
    await wrapper.get('input[type="search"]').setValue('  student ')
    await wrapper.get('form[role="search"]').trigger('submit')
    await flushPromises()
    expect(mocks.listUsers).toHaveBeenLastCalledWith({ q: 'student', limit: 20, offset: 0 })
    await wrapper.findAll('[data-test="user-row"]')[1]!.trigger('click')
    expect(wrapper.emitted('update:userId')).toEqual([['u-2']])
  })

  it('shows the selected user profile and audit records', async () => {
    mocks.listLedger.mockResolvedValue({
      items: [
        entry({ id: 12, reasonCode: 'penalty', requestedDelta: -20, appliedDelta: -10, scoreAfter: 0, suggestionId: 4, reviewId: 33, note: null, createdByDisplayName: null }),
        entry({ id: 11, reversesEntryId: 9, requestedDelta: 10, appliedDelta: 10, note: '誤判' }),
        entry({ isReversed: true }),
      ],
      total: 3,
    })
    const wrapper = mount(CreditScorePanel, { props: { userId: USER } })
    await flushPromises()
    expect(mocks.getUser).toHaveBeenCalledWith(USER)
    expect(mocks.listLedger).toHaveBeenCalledWith({ userId: USER, limit: 20, offset: 0 })
    const profile = wrapper.get('[data-test="profile"]')
    expect(profile.text()).toContain('小華')
    expect(profile.text()).toContain('student@example.test')
    expect(profile.text()).toContain('40/ 100')
    const records = wrapper.findAll('[data-test="credit-entry"]')
    expect(records[0]!.text()).toContain('確認扣分')
    expect(records[0]!.text()).toContain('要求 -20，已達上下限')
    expect(records[0]!.text()).toContain('評論 #33')
    expect(records[0]!.text()).toContain('操作者 系統')
    expect(records[1]!.text()).toContain('撤銷手動調整')
    expect(records[1]!.text()).toContain('撤銷 #9')
    expect(records[2]!.text()).toContain('已撤銷')
    // Only a live manual adjustment can be revoked here.
    expect(records.map(r => r.find('[data-action="revoke"]').exists())).toEqual([false, false, false])
  })

  it('validates and submits a manual deduction', async () => {
    mocks.adjust.mockResolvedValue(entry({ id: 20, requestedDelta: -15, appliedDelta: -15, scoreAfter: 25 }))
    const wrapper = mount(CreditScorePanel, { props: { userId: USER } })
    await flushPromises()
    const form = wrapper.get('[data-test="adjust-form"]')
    await form.trigger('submit')
    expect(form.text()).toContain('請輸入 1–100 的整數')
    await form.get('input[type="number"]').setValue('15')
    await form.trigger('submit')
    expect(form.text()).toContain('請填寫調整原因')
    expect(mocks.adjust).not.toHaveBeenCalled()
    await form.get('input[type="text"]').setValue(' 洗版 ')
    await form.trigger('submit')
    await flushPromises()
    expect(mocks.adjust).toHaveBeenCalledWith(USER, -15, '洗版')
    expect(wrapper.get('[role="status"]').text()).toContain('已調整 -15，目前 25 分')
    expect(mocks.getUser).toHaveBeenCalledTimes(2)
    expect(mocks.listUsers).toHaveBeenCalledTimes(2)
  })

  it('explains when an addition is capped', async () => {
    mocks.adjust.mockResolvedValue(entry({ id: 21, requestedDelta: 80, appliedDelta: 60, scoreAfter: 100 }))
    const wrapper = mount(CreditScorePanel, { props: { userId: USER } })
    await flushPromises()
    const form = wrapper.get('[data-test="adjust-form"]')
    await form.get('input[value="plus"]').setValue(true)
    await form.get('input[type="number"]').setValue('80')
    await form.get('input[type="text"]').setValue('申訴成立')
    await form.trigger('submit')
    await flushPromises()
    expect(mocks.adjust).toHaveBeenCalledWith(USER, 80, '申訴成立')
    expect(wrapper.get('[role="status"]').text()).toContain('要求 +80，因分數範圍 0–100 實際 +60，目前 100 分')
  })

  it('revokes a manual adjustment with a reason', async () => {
    mocks.revoke.mockResolvedValue(entry({ id: 22, reversesEntryId: 9, requestedDelta: 10, appliedDelta: 10, scoreAfter: 50 }))
    const wrapper = mount(CreditScorePanel, { props: { userId: USER } })
    await flushPromises()
    await wrapper.get('[data-action="revoke"]').trigger('click')
    expect(wrapper.text()).toContain('另外寫一筆 +10 的反向紀錄')
    await wrapper.get('[data-action="submit"]').trigger('submit')
    expect(wrapper.text()).toContain('請填寫撤銷原因')
    await wrapper.get('textarea').setValue('誤操作')
    await wrapper.get('.record__confirm').trigger('submit')
    await flushPromises()
    expect(mocks.revoke).toHaveBeenCalledWith(9, '誤操作')
    expect(wrapper.get('[role="status"]').text()).toContain('已撤銷紀錄 #9（+10），目前 50 分')
  })

  it('reports an already revoked adjustment', async () => {
    mocks.revoke.mockRejectedValue(new ApiError('conflict', 409))
    const wrapper = mount(CreditScorePanel, { props: { userId: USER } })
    await flushPromises()
    await wrapper.get('[data-action="revoke"]').trigger('click')
    await wrapper.get('textarea').setValue('r')
    await wrapper.get('.record__confirm').trigger('submit')
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toContain('這筆紀錄已被撤銷')
  })

  it('handles an unknown user', async () => {
    mocks.getUser.mockRejectedValue(new ApiError('missing', 404))
    const wrapper = mount(CreditScorePanel, { props: { userId: USER } })
    await flushPromises()
    expect(wrapper.text()).toContain('找不到這位使用者')
    await wrapper.get('[role="alert"] button').trigger('click')
    expect(wrapper.emitted('update:userId')).toEqual([[undefined]])
  })
})
