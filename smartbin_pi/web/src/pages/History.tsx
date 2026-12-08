import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ChevronRight, ImageOff, Inbox } from 'lucide-react'
import { api, type SmartEvent } from '../lib/api'
import { useDevice } from '../lib/device'
import { CLASS_VI, classVi, dateTime, grams, pct, RESULT_VI } from '../lib/format'
import { Badge, Card, Empty, inputCls, PageTitle, Skeleton } from '../components/ui'

export function resultBadge(e: SmartEvent) {
  if (e.result === 'ERROR') return <Badge tone="bad">{RESULT_VI.ERROR}</Badge>
  if (e.result === 'REJECT') return <Badge tone="warn">{RESULT_VI.REJECT}</Badge>
  if (e.corrected_class && e.corrected_class !== e.top_class) return <Badge tone="warn">Sai loại</Badge>
  if (e.uncertain) return <Badge>Không chắc</Badge>
  return null
}

export function EventRow({ e }: { e: SmartEvent }) {
  return (
    <li>
      <Link to={`/lich-su/${e.event_id}`} className="flex items-center gap-3 rounded-xl p-3 transition-colors hover:bg-sunken">
        <div className="size-14 shrink-0 overflow-hidden rounded-lg bg-sunken">
          {e.image_path ? (
            <img src={`/uploads/${e.image_path}`} alt="" loading="lazy" className="size-full object-cover" />
          ) : (
            <ImageOff aria-hidden size={18} className="m-auto mt-4 text-muted" />
          )}
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate font-medium">
            {e.result === 'BIN' ? classVi(e.corrected_class ?? e.top_class) : RESULT_VI[e.result]}
            {e.bin_name && <span className="font-normal text-muted"> · thùng {e.bin_name}</span>}
          </p>
          <p className="text-xs text-muted">
            {dateTime(e.ts)}
            {e.top_prob !== null && e.result === 'BIN' && <> · tin cậy {pct(e.top_prob * 100)}</>}
            {e.weight_g !== null && <> · cân {grams(e.weight_g)}</>}
          </p>
        </div>
        {resultBadge(e)}
        <ChevronRight aria-hidden size={18} className="shrink-0 text-muted" />
      </Link>
    </li>
  )
}

export function History() {
  const { device, overview } = useDevice()
  const [sp, setSp] = useSearchParams()
  const [limit, setLimit] = useState(50)
  const f = { bin: sp.get('bin') ? Number(sp.get('bin')) : null, class: sp.get('class') ?? '', result: sp.get('result') ?? '', date: sp.get('date') ?? '' }
  const set = (k: string, v: string) => {
    const n = new URLSearchParams(sp)
    if (v) n.set(k, v)
    else n.delete(k)
    setSp(n, { replace: true })
  }
  const q = useQuery({
    queryKey: ['events', device, f, limit],
    queryFn: () => api.events({ device, ...f, limit }),
    enabled: !!device,
    refetchInterval: 5000,
  })

  return (
    <>
      <PageTitle title="Lịch sử" kicker="Mọi lượt rác đã đặt lên khay" />
      <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <select aria-label="Lọc theo thùng" className={inputCls} value={f.bin ?? ''} onChange={(e) => set('bin', e.target.value)}>
          <option value="">Mọi thùng</option>
          {overview?.bins?.map((b) => <option key={b.id} value={b.id}>Thùng {b.name}</option>)}
        </select>
        <select aria-label="Lọc theo loại rác" className={inputCls} value={f.class} onChange={(e) => set('class', e.target.value)}>
          <option value="">Mọi loại rác</option>
          {Object.entries(CLASS_VI).filter(([k]) => k !== 'none').map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select aria-label="Lọc theo kết quả" className={inputCls} value={f.result} onChange={(e) => set('result', e.target.value)}>
          <option value="">Mọi kết quả</option>
          {Object.entries(RESULT_VI).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <input aria-label="Lọc theo ngày" type="date" className={inputCls} value={f.date} onChange={(e) => set('date', e.target.value)} />
      </div>
      <Card flush className="p-2">
        {q.isPending ? (
          <div className="space-y-2 p-3">{[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-14" />)}</div>
        ) : q.error ? (
          <p className="p-5 text-sm text-bad">Không tải được lịch sử: {q.error.message}</p>
        ) : q.data?.length ? (
          <>
            <ul className="divide-y divide-line">{q.data.map((e) => <EventRow key={e.event_id} e={e} />)}</ul>
            {q.data.length >= limit && (
              <button onClick={() => setLimit(limit + 50)} className="min-h-11 w-full cursor-pointer rounded-xl text-sm font-medium text-moss hover:bg-sunken">
                Xem thêm
              </button>
            )}
          </>
        ) : (
          <Empty icon={Inbox} title="Không có lượt nào khớp bộ lọc">Thử bỏ bớt bộ lọc.</Empty>
        )}
      </Card>
    </>
  )
}
