import { Link } from 'react-router-dom'
import { Lock } from 'lucide-react'
import type { BinInfo, Fill } from '../lib/api'
import { pct } from '../lib/format'
import { Badge, cx } from './ui'

export function levelTone(level: Fill['level']) {
  return level === 'full' ? 'bad' : level === 'warn' ? 'warn' : 'good'
}

export function levelText(fill: Fill | null | undefined) {
  if (!fill || fill.pct === null || !fill.fresh) return 'Không rõ'
  return fill.level === 'full' ? 'Đầy' : fill.level === 'warn' ? 'Sắp đầy' : 'Bình thường'
}

/** Thanh mức rác dựng đứng như lòng thùng; có vạch ngưỡng sắp đầy. */
export function FillBar({ fill, size = 'md' }: { fill: Fill | null | undefined; size?: 'md' | 'lg' }) {
  const known = fill && fill.pct !== null && fill.fresh
  const v = known ? fill.pct! : 0
  const color = !known ? 'bg-line' : fill!.level === 'full' ? 'bg-bad' : fill!.level === 'warn' ? 'bg-warn' : 'bg-moss'
  return (
    <div
      role="meter"
      aria-label="Mức rác trong thùng"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={known ? Math.round(v) : undefined}
      aria-valuetext={known ? `${Math.round(v)}%, ${levelText(fill)}` : 'Không rõ'}
      className={cx('relative overflow-hidden rounded-xl bg-sunken', size === 'lg' ? 'h-48 w-24' : 'h-24 w-12')}
    >
      <div className={cx('absolute inset-x-0 bottom-0 transition-[height] duration-700 ease-out', color)} style={{ height: `${v}%` }} />
      {fill && (
        <div aria-hidden className="absolute inset-x-0 border-t border-dashed border-ink/30" style={{ bottom: `${fill.warn_pct}%` }} />
      )}
    </div>
  )
}

export function BinCard({ bin, fill }: { bin: BinInfo; fill: Fill | null | undefined }) {
  const content = (
    <>
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-medium text-muted">Thùng {bin.id}</p>
          <h3 className="font-serif text-lg font-semibold leading-tight">{bin.name}</h3>
        </div>
        {bin.monitored ? <Badge tone={levelTone(fill?.level ?? null)} dot>{levelText(fill)}</Badge> : <Badge><Lock aria-hidden size={12} />Mô phỏng</Badge>}
      </div>
      <div className="mt-4 flex items-end justify-between gap-3">
        <div>
          <p className="tabular text-3xl font-semibold">{bin.monitored ? pct(fill?.fresh ? fill.pct : null) : bin.today}</p>
          <p className="text-xs text-muted">{bin.monitored ? 'độ đầy' : 'lượt hôm nay'}</p>
        </div>
        {bin.monitored && <FillBar fill={fill} />}
      </div>
      {bin.monitored && <p className="mt-3 text-xs text-muted">{bin.today} lượt hôm nay · {bin.since_empty} lượt từ lần đổ trước</p>}
    </>
  )
  const cls = 'block h-full rounded-2xl border border-line bg-surface p-5'
  if (!bin.monitored)
    return (
      <div className={cx(cls, 'opacity-70')} title="Thùng mô phỏng: chưa gắn cảm biến, không có trang chi tiết">
        {content}
      </div>
    )
  return (
    <Link to={`/thung/${bin.id}`} className={cx(cls, 'cursor-pointer transition-colors duration-150 hover:border-moss')}>
      {content}
    </Link>
  )
}
