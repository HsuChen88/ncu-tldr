import type { PointEntry } from '@/api/points'

const REASON_LABELS: Record<string, string> = {
  review_base: '評論通過',
  review_specific: '具體內容加分',
  first_writer: '第一位撰寫者',
  shop_purchase: '商城購買',
}

export function pointReasonLabel(code: string): string {
  return REASON_LABELS[code] ?? code
}

export function formatPointAmount(amount: number): string {
  return amount > 0 ? `+${amount}` : String(amount)
}

/** 一筆帳本紀錄的狀態文字 */
export function pointEntryState(
  entry: Pick<PointEntry, 'reversesEntryId' | 'revokeSource' | 'isRevoked'> & { reasonCode?: string },
): string {
  if (entry.reasonCode === 'shop_purchase')
    return '已扣點'
  if (entry.reversesEntryId != null)
    return entry.revokeSource === 'admin' ? '管理員撤銷' : '系統收回'
  return entry.isRevoked ? '已撤銷' : '有效'
}
