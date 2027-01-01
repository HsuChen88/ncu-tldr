/** 商品圖示（後端只回 id 與名稱） */
const ICONS: Record<string, string> = {
  lottery_ticket: '🎟️',
  coupon: '🏷️',
  sticker_dolphin: '🐬',
  sticker_books: '📚',
  sticker_sparkle: '✨',
}

export function productIcon(productId: string): string {
  return ICONS[productId] ?? '🎁'
}

export interface VendingSlot {
  code: string
  productId: string
  tone: 'ticket' | 'coupon' | 'sticker'
}

/** 販賣機的三層貨架：每格對應一個商品 */
export const VENDING_SHELVES: { label: string, slots: VendingSlot[] }[] = [
  {
    label: '抽獎券',
    slots: ['A1', 'A2', 'A3'].map(code => ({ code, productId: 'lottery_ticket', tone: 'ticket' as const })),
  },
  {
    label: '折價券',
    slots: ['B1', 'B2', 'B3'].map(code => ({ code, productId: 'coupon', tone: 'coupon' as const })),
  },
  {
    label: '原創貼圖',
    slots: [
      { code: 'C1', productId: 'sticker_dolphin', tone: 'sticker' as const },
      { code: 'C2', productId: 'sticker_books', tone: 'sticker' as const },
      { code: 'C3', productId: 'sticker_sparkle', tone: 'sticker' as const },
    ],
  },
]
