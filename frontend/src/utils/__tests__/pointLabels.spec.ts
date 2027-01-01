import { describe, expect, it } from 'vitest'
import { formatPointAmount, pointEntryState, pointReasonLabel } from '../pointLabels'

describe('pointLabels', () => {
  it('labels reason codes and falls back to the code', () => {
    expect(pointReasonLabel('review_base')).toBe('評論通過')
    expect(pointReasonLabel('review_specific')).toBe('具體內容加分')
    expect(pointReasonLabel('first_writer')).toBe('第一位撰寫者')
    expect(pointReasonLabel('other')).toBe('other')
  })

  it('signs amounts', () => {
    expect(formatPointAmount(20)).toBe('+20')
    expect(formatPointAmount(-5)).toBe('-5')
  })

  it('describes grant and reversal states', () => {
    expect(pointEntryState({ reversesEntryId: null, revokeSource: null, isRevoked: false })).toBe('有效')
    expect(pointEntryState({ reversesEntryId: null, revokeSource: null, isRevoked: true })).toBe('已撤銷')
    expect(pointEntryState({ reversesEntryId: 3, revokeSource: 'system', isRevoked: false })).toBe('系統收回')
    expect(pointEntryState({ reversesEntryId: 3, revokeSource: 'admin', isRevoked: false })).toBe('管理員撤銷')
    expect(pointEntryState({ reversesEntryId: null, revokeSource: null, isRevoked: false, reasonCode: 'shop_purchase' })).toBe('已扣點')
    expect(pointReasonLabel('shop_purchase')).toBe('商城購買')
  })
})
