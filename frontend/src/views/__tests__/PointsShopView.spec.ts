import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import PointsShopView from '../PointsShopView.vue'

const { getMyPointsMock } = vi.hoisted(() => ({ getMyPointsMock: vi.fn() }))
vi.mock('@/api/points', () => ({ getMyPoints: getMyPointsMock }))

const base = { reviewId: 1, reviewVersion: 1, courseId: 2, courseTitle: '微積分', revokeSource: null, createdAt: '2026-12-01T00:00:00Z' }

describe('pointsShopView', () => {
  beforeEach(() => {
    getMyPointsMock.mockReset().mockResolvedValue({
      balance: 1200,
      total: 3,
      entries: [
        { ...base, id: 3, amount: -5, reasonCode: 'review_base', reversesEntryId: 1, revokeSource: 'system', isRevoked: false },
        { ...base, id: 2, amount: 20, reasonCode: 'review_specific', reversesEntryId: null, isRevoked: false },
        { ...base, id: 1, amount: 5, reasonCode: 'review_base', reversesEntryId: null, isRevoked: true },
      ],
    })
  })

  it('shows the balance in the wallet and the history on demand', async () => {
    const wrapper = mount(PointsShopView, { attachTo: document.body })
    await flushPromises()
    expect(wrapper.get('[data-test="balance"]').text()).toBe('1,200')
    expect(wrapper.find('[data-test="history-item"]').exists()).toBe(false)

    await wrapper.get('.wallet__button').trigger('click')
    const items = wrapper.findAll('[data-test="history-item"]')
    expect(items).toHaveLength(3)
    expect(items[0]!.text()).toContain('收回：評論通過')
    expect(items[0]!.text()).toContain('-5')
    expect(items[1]!.text()).toContain('+20')
    expect(items[2]!.find('.wallet__item-amount--void').exists()).toBe(true)

    await wrapper.get('.wallet__panel').trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('[data-test="history-item"]').exists()).toBe(false)

    await wrapper.get('.wallet__button').trigger('click')
    document.body.click()
    await flushPromises()
    expect(wrapper.find('.wallet__panel').exists()).toBe(false)
    wrapper.unmount()
  })

  it('reports a load failure', async () => {
    getMyPointsMock.mockRejectedValue(new Error('boom'))
    const wrapper = mount(PointsShopView)
    await flushPromises()
    expect(wrapper.text()).toContain('無法載入')
  })

  it('shows the balance in the vending display and a picked slot', async () => {
    const wrapper = mount(PointsShopView)
    await flushPromises()
    const display = () => wrapper.get('[data-test="vending-display"]').text()
    expect(display()).toBe('餘額 1,200 點')

    const slots = wrapper.findAll('[data-test="vending-slot"]')
    expect(slots).toHaveLength(9)
    await slots[3]!.trigger('click')
    expect(display()).toBe('B1 折價券・即將上架')
    expect(slots[3]!.attributes('aria-pressed')).toBe('true')
    await slots[3]!.trigger('click')
    expect(display()).toBe('餘額 1,200 點')
  })

  it('shows a picked market item on the chalkboard', async () => {
    const wrapper = mount(PointsShopView)
    await flushPromises()
    const board = () => wrapper.get('[data-test="chalkboard"]').text()
    expect(board()).toBe('今日砸貨 敬請期待')
    await wrapper.get('[aria-label="雞蛋，即將上架"]').trigger('click')
    expect(board()).toBe('雞蛋・即將上架')
    await wrapper.get('[aria-label="青菜，即將上架"]').trigger('click')
    expect(board()).toBe('青菜・即將上架')
  })
})
