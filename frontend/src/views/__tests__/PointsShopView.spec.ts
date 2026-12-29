import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import PointsShopView from '../PointsShopView.vue'

const { getMyPointsMock } = vi.hoisted(() => ({ getMyPointsMock: vi.fn() }))
vi.mock('@/api/points', () => ({ getMyPoints: getMyPointsMock }))

const base = { reviewId: 1, reviewVersion: 1, courseId: 2, courseTitle: '微積分', revokeSource: null, createdAt: '2026-12-01T00:00:00Z' }

describe('pointsShopView', () => {
  beforeEach(() => {
    getMyPointsMock.mockReset().mockResolvedValue({
      balance: 20,
      total: 3,
      entries: [
        { ...base, id: 3, amount: -5, reasonCode: 'review_base', reversesEntryId: 1, revokeSource: 'system', isRevoked: false },
        { ...base, id: 2, amount: 20, reasonCode: 'review_specific', reversesEntryId: null, isRevoked: false },
        { ...base, id: 1, amount: 5, reasonCode: 'review_base', reversesEntryId: null, isRevoked: true },
      ],
    })
  })

  it('shows the balance and the history on demand', async () => {
    const wrapper = mount(PointsShopView)
    await flushPromises()
    expect(wrapper.get('[data-test="balance"]').text()).toBe('20')
    expect(wrapper.find('[data-test="history-item"]').exists()).toBe(false)

    await wrapper.get('.points-shop__history-toggle').trigger('click')
    const items = wrapper.findAll('[data-test="history-item"]')
    expect(items).toHaveLength(3)
    expect(items[0]!.text()).toContain('收回：評論通過')
    expect(items[0]!.text()).toContain('-5')
    expect(items[1]!.text()).toContain('+20')
    expect(items[2]!.find('.points-shop__history-amount--void').exists()).toBe(true)
  })

  it('reports a load failure', async () => {
    getMyPointsMock.mockRejectedValue(new Error('boom'))
    const wrapper = mount(PointsShopView)
    await flushPromises()
    expect(wrapper.text()).toContain('無法載入積分')
  })
})
