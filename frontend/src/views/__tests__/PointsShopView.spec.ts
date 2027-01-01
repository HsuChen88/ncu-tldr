import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import PointsShopView from '../PointsShopView.vue'

const { getMyPointsMock, getProductsMock, buyMock, listMock } = vi.hoisted(() => ({
  getMyPointsMock: vi.fn(),
  getProductsMock: vi.fn(),
  buyMock: vi.fn(),
  listMock: vi.fn(),
}))
vi.mock('@/api/points', () => ({ getMyPoints: getMyPointsMock }))
vi.mock('@/api/shop', () => ({
  getProducts: getProductsMock,
  buyProduct: buyMock,
  getMyPurchases: listMock,
  INSUFFICIENT_POINTS: 'insufficient_points',
}))

const base = { reviewId: 1, reviewVersion: 1, courseId: 2, courseTitle: '微積分', revokeSource: null, createdAt: '2026-12-01T00:00:00Z' }

enableAutoUnmount(afterEach)

describe('pointsShopView', () => {
  beforeEach(() => {
    vi.stubGlobal('crypto', { randomUUID: () => 'req-1' })
    vi.stubGlobal('matchMedia', () => ({ matches: true }))
    getProductsMock.mockReset().mockResolvedValue([{ id: 'coupon', name: '折價券', kind: 'coupon', price: 100 }])
    listMock.mockReset().mockResolvedValue({ items: [], total: 0 })
    buyMock.mockReset().mockResolvedValue({
      purchase: { id: 5, productId: 'coupon', productName: '折價券', kind: 'coupon', price: 100, createdAt: '2026-12-29T00:00:00Z' },
      balance: 1100,
    })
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

  afterEach(() => {
    vi.unstubAllGlobals()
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
  })

  it('reports a load failure', async () => {
    getMyPointsMock.mockRejectedValue(new Error('boom'))
    const wrapper = mount(PointsShopView)
    await flushPromises()
    expect(wrapper.text()).toContain('無法載入')
  })

  it('buys from the vending machine, shows the receipt and opens my items', async () => {
    const wrapper = mount(PointsShopView, { attachTo: document.body })
    await flushPromises()
    expect(wrapper.get('[data-test="vending-display"]').text()).toContain('餘額 1,200 點')

    await wrapper.findAll('[data-test="vending-slot"]')[3]!.trigger('click')
    await wrapper.get('[data-test="coin-slot"]').trigger('click')
    await flushPromises()
    expect(buyMock).toHaveBeenCalledWith('coupon', 'req-1')
    await vi.waitFor(() => expect(document.querySelector('[data-test="purchase-dialog"]')).not.toBeNull())
    const receipt = document.querySelector('[data-test="purchase-dialog"]')!
    expect(receipt.textContent).toContain('購買成功！')
    expect(receipt.textContent).toContain('折價券')
    expect(receipt.textContent).toContain('1,100 點')
    expect(getMyPointsMock).toHaveBeenCalledTimes(2)

    ;(document.querySelector('[data-action="open-items"]') as HTMLButtonElement).click()
    await flushPromises()
    expect(document.querySelector('[data-test="purchase-dialog"]')).toBeNull()
    expect(document.querySelector('[data-test="my-items"]')).not.toBeNull()
    expect(listMock).toHaveBeenCalledTimes(1)
  })

  it('opens my items from the header button', async () => {
    const wrapper = mount(PointsShopView, { attachTo: document.body })
    await flushPromises()
    await wrapper.get('[data-test="open-items"]').trigger('click')
    await flushPromises()
    expect(document.querySelector('[data-test="my-items"]')).not.toBeNull()
  })

  it('renders the market stall as a static display', async () => {
    const wrapper = mount(PointsShopView)
    await flushPromises()
    const market = wrapper.get('.market')
    expect(market.findAll('[data-test="produce"]')).toHaveLength(7)
    expect(market.findAll('button')).toHaveLength(0)
    expect(market.text()).not.toContain('原價')
  })
})
