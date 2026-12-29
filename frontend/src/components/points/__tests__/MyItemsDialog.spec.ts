import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import MyItemsDialog from '../MyItemsDialog.vue'

const { listMock } = vi.hoisted(() => ({ listMock: vi.fn() }))
vi.mock('@/api/shop', () => ({ getMyPurchases: listMock }))

function purchase(id: number, productId: string, productName: string, price: number) {
  return { id, productId, productName, kind: null, price, createdAt: '2026-12-29T00:00:00Z' }
}

enableAutoUnmount(afterEach)

describe('myItemsDialog', () => {
  beforeEach(() => {
    listMock.mockReset().mockResolvedValue({
      items: [purchase(3, 'coupon', '折價券', 100), purchase(2, 'lottery_ticket', '抽獎券', 50), purchase(1, 'lottery_ticket', '抽獎券', 50)],
      total: 3,
    })
  })

  it('loads on open, groups items and lists the history', async () => {
    const wrapper = mount(MyItemsDialog, { props: { open: false }, attachTo: document.body })
    expect(listMock).not.toHaveBeenCalled()
    await wrapper.setProps({ open: true })
    await flushPromises()
    const tiles = document.querySelectorAll('[data-test="item-tile"]')
    expect(Array.from(tiles, t => t.textContent?.replace(/\s+/g, ''))).toEqual(['🏷️折價券×1', '🎟️抽獎券×2'])
    expect(document.querySelectorAll('[data-test="purchase-row"]')).toHaveLength(3)
    expect(document.body.textContent).toContain('購買紀錄（3）')
  })

  it('shows an empty state and closes on Escape', async () => {
    listMock.mockResolvedValue({ items: [], total: 0 })
    const wrapper = mount(MyItemsDialog, { props: { open: true }, attachTo: document.body })
    await flushPromises()
    expect(document.body.textContent).toContain('還沒有買過東西')
    document.querySelector('.shop-modal')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    expect(wrapper.emitted('close')).toHaveLength(1)
  })
})
