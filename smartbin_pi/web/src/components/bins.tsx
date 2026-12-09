import { Link } from 'react-router-dom'
import { Lock } from 'lucide-react'
import type { BinInfo, Fill } from '../lib/api'
import { pct } from '../lib/format'
import { Badge, cx } from './ui'
import { BinShell, binAccent, ClassTag } from './trash'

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

const DASH = '_'

/** Thẻ thùng hình thùng rác: mọi thùng đều có độ đầy + cân; thùng chưa lắp cảm biến hiện "_" ở các số đó. */
export function BinCard({ bin, fill, grams }: { bin: BinInfo; fill: Fill | null | undefined; grams: number | null | undefined }) {
  const on = bin.monitored
  const known = !!(on && fill?.fresh && fill.pct !== null)
  const shell = (
    <BinShell accent={binAccent(bin.id)} pct={known ? fill!.pct : null} level={fill?.level} installed={on}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-medium text-muted">Thùng {bin.id}</p>
          <h3 className="font-serif text-lg font-semibold leading-tight">{bin.name}</h3>
        </div>
      </div>
      <div className="mt-2">
        {on ? <Badge tone={levelTone(fill?.level ?? null)} dot>{levelText(fill)}</Badge> : <Badge><Lock aria-hidden size={12} />Chưa lắp</Badge>}
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-3">
        <div>
          <dt className="text-xs text-muted">Độ đầy</dt>
          <dd className={cx('tabular text-3xl font-semibold', !known && 'text-muted')}>{known ? pct(fill!.pct) : DASH}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Khối lượng</dt>
          <dd className={cx('tabular text-xl font-semibold leading-[2.25rem]', grams == null && 'text-muted')}>{grams == null ? DASH : `${Math.round(grams)} g`}</dd>
        </div>
      </dl>
      {!!bin.classes?.length && (
        <ul className="mt-4 flex flex-wrap gap-1.5">
          {bin.classes.map((c) => (
            <li key={c} className="rounded-full bg-sunken/80 px-2.5 py-1 text-xs">
              <ClassTag cls={c} />
            </li>
          ))}
        </ul>
      )}
      <p className="mt-3 text-xs text-muted">
        {bin.today} lượt hôm nay{on ? ` · ${bin.since_empty} lượt từ lần đổ trước` : ''}
      </p>
    </BinShell>
  )
  if (!on)
    return (
      <div className="h-full opacity-80" title="Thùng này chưa lắp cảm biến độ đầy và cân">
        {shell}
      </div>
    )
  return (
    <Link to={`/thung/${bin.id}`} className="block h-full transition-transform duration-150 hover:-translate-y-0.5">
      {shell}
    </Link>
  )
}
