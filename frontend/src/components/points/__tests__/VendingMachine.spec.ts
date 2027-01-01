import type { Product } from '@/api/shop'
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/client'
import VendingMachine from '../VendingMachine.vue'

const { buyMock } = vi.hoisted(() => ({ buyMock: vi.fn() }))
vi.mock('@/api/shop', () => ({ buyProduct: buyMock, INSUFFICIENT_POINTS: 'insufficient_points' }))

const PRODUCTS: Product[] = [
  { id: 'lottery_ticket', name: '抽獎券', kind: 'ticket', price: 50 },
  { id: 'coupon', name: '折價券', kind: 'coupon', price: 100 },
  { id: 'sticker_dolphin', name: '海豚貼圖', kind: 'sticker', price: 30 },
  { id: 'sticker_books', name: '書本貼圖', kind: 'sticker', price: 30 },
  { id: 'sticker_sparkle', name: '閃亮貼圖', kind: 'sticker', price: 30 },
]

function mountMachine(balance: number | null = 80) {
  return mount(VendingMachine, { props: { balance, products: PRODUCTS } })
}

const display = (w: ReturnType<typeof mountMachine>) => w.get('[data-test="vending-display"]').text()
const slot = (w: ReturnType<typeof mountMachine>, index: number) => w.findAll('[data-test="vending-slot"]')[index]!
const coinSlot = (w: ReturnType<typeof mountMachine>) => w.get('[data-test="coin-slot"]')

describe('vendingMachine', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.stubGlobal('crypto', { randomUUID: () => 'req-1' })
    buyMock.mockReset().mockResolvedValue({
      purchase: { id: 9, productId: 'lottery_ticket', productName: '抽獎券', kind: 'ticket', price: 50, createdAt: '2026-12-29T00:00:00Z' },
      balance: 30,
    })
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('shows prices on the slot tags', () => {
    const wrapper = mountMachine()
    expect(slot(wrapper, 0).text()).toContain('50 點')
    expect(slot(wrapper, 3).text()).toContain('100 點')
    expect(slot(wrapper, 6).text()).toContain('30 點')
  })

  it('keeps the coin slot off until an affordable item is chosen', async () => {
    const wrapper = mountMachine()
    expect(coinSlot(wrapper).attributes('disabled')).toBeDefined()

    await slot(wrapper, 3).trigger('click')
    expect(display(wrapper)).toContain('餘額不足')
    expect(coinSlot(wrapper).attributes('disabled')).toBeDefined()

    await slot(wrapper, 0).trigger('click')
    expect(display(wrapper)).toContain('A1 抽獎券 50 點')
    expect(display(wrapper)).toContain('請按投幣口')
    expect(coinSlot(wrapper).attributes('disabled')).toBeUndefined()
    expect(coinSlot(wrapper).classes()).toContain('vending__coin-slot--lit')
  })

  it('drops a coin, buys once and dispenses the item', async () => {
    const wrapper = mountMachine()
    await slot(wrapper, 0).trigger('click')
    await coinSlot(wrapper).trigger('click')
    await coinSlot(wrapper).trigger('click')
    expect(wrapper.find('[data-test="coin"]').exists()).toBe(true)
    expect(display(wrapper)).toBe('投幣中…')
    expect(buyMock).toHaveBeenCalledTimes(1)
    expect(buyMock).toHaveBeenCalledWith('lottery_ticket', 'req-1')
    expect(wrapper.emitted('purchased')).toBeUndefined()

    await vi.advanceTimersByTimeAsync(700)
    await flushPromises()
    expect(wrapper.emitted('purchased')?.[0]?.[0]).toMatchObject({ balance: 30 })
    expect(wrapper.find('[data-test="coin"]').exists()).toBe(false)
    expect(wrapper.get('[data-test="dispensed"]').text()).toBe('🎟️')
    expect(slot(wrapper, 0).attributes('aria-pressed')).toBe('false')
  })

  it('reports insufficient points from the server', async () => {
    buyMock.mockRejectedValue(new ApiError('insufficient_points', 409))
    const wrapper = mountMachine()
    await slot(wrapper, 0).trigger('click')
    await coinSlot(wrapper).trigger('click')
    await vi.advanceTimersByTimeAsync(700)
    await flushPromises()
    expect(display(wrapper)).toContain('餘額不足')
    expect(wrapper.emitted('purchased')).toBeUndefined()
  })

  it('reports other failures', async () => {
    buyMock.mockRejectedValue(new ApiError('boom', 500))
    const wrapper = mountMachine()
    await slot(wrapper, 6).trigger('click')
    await coinSlot(wrapper).trigger('click')
    await vi.advanceTimersByTimeAsync(700)
    await flushPromises()
    expect(display(wrapper)).toContain('購買失敗')
  })

  it('disables slots when the catalog has not loaded', () => {
    const wrapper = mount(VendingMachine, { props: { balance: 80, products: [] } })
    expect(slot(wrapper, 0).attributes('disabled')).toBeDefined()
  })
})
