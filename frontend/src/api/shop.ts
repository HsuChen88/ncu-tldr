import { request } from './client'

export type ProductKind = 'ticket' | 'coupon' | 'sticker'

export interface Product {
  id: string
  name: string
  kind: ProductKind
  price: number
}

export interface Purchase {
  id: number
  productId: string
  productName: string
  kind: ProductKind | null
  price: number
  createdAt: string
}

export interface PurchaseResult {
  purchase: Purchase
  balance: number
}

export interface PurchasePage {
  items: Purchase[]
  total: number
}

/** 後端在餘額不足時回 409 與這個 detail */
export const INSUFFICIENT_POINTS = 'insufficient_points'

export async function getProducts(): Promise<Product[]> {
  return await request<Product[]>('/api/v1/shop/products')
}

export async function buyProduct(productId: string, requestId: string): Promise<PurchaseResult> {
  return await request<PurchaseResult>('/api/v1/shop/purchases', {
    method: 'POST',
    body: JSON.stringify({ productId, requestId }),
  })
}

export async function getMyPurchases(limit = 100, offset = 0): Promise<PurchasePage> {
  return await request<PurchasePage>(`/api/v1/shop/purchases?limit=${limit}&offset=${offset}`)
}
