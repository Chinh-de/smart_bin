// Định dạng số / thời gian kiểu Việt Nam + tên lớp rác tiếng Việt.

const nf0 = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 0 })
const nf1 = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 })

export const num = (v: number | null | undefined, digits: 0 | 1 = 0) =>
  v === null || v === undefined ? '—' : (digits ? nf1 : nf0).format(v)

export function grams(v: number | null | undefined) {
  if (v === null || v === undefined) return '—'
  return Math.abs(v) >= 1000 ? `${nf1.format(v / 1000)} kg` : `${nf0.format(v)} g`
}

export const pct = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${nf0.format(v)}%`)

export function time(ts: string | null | undefined) {
  return ts ? ts.slice(11, 16) : '—'
}

export function dateTime(ts: string | null | undefined) {
  if (!ts) return '—'
  const d = new Date(ts)
  return d.toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' })
}

export function ago(ts: string | null | undefined) {
  if (!ts) return '—'
  const s = (Date.now() - new Date(ts).getTime()) / 1000
  if (s < 60) return 'vừa xong'
  if (s < 3600) return `${Math.floor(s / 60)} phút trước`
  if (s < 86400) return `${Math.floor(s / 3600)} giờ trước`
  return `${Math.floor(s / 86400)} ngày trước`
}

export const CLASS_VI: Record<string, string> = {
  battery: 'Pin',
  biological: 'Hữu cơ',
  cardboard: 'Bìa carton',
  clothes: 'Quần áo',
  glass: 'Thuỷ tinh',
  metal: 'Kim loại',
  paper: 'Giấy',
  plastic: 'Nhựa',
  shoes: 'Giày dép',
  trash: 'Rác khác',
  none: 'Không có vật',
}

export const classVi = (c: string | null | undefined) => (c ? (CLASS_VI[c] ?? c) : '—')

export const RESULT_VI = { BIN: 'Đã phân loại', REJECT: 'Từ chối', ERROR: 'Lỗi kẹt' } as const
