import { useMemo, useState } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ArrowLeft, Clock, Gauge, Inbox, Lock, PackageCheck, Scale, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { useDevice } from '../lib/device'
import { ago, dateTime, grams, num, pct } from '../lib/format'
import { Badge, Button, Card, CardTitle, Confirm, Empty, PageTitle, Segmented, Skeleton } from '../components/ui'
import { levelText, levelTone } from '../components/bins'
import { BinIllustration, binAccent } from '../components/trash'
import { useToast } from '../components/toast'

type Range = '24' | '168'
const axis = { fontSize: 12, fill: 'var(--color-muted)' }
const tooltipStyle = {
  contentStyle: { background: 'var(--color-surface)', border: '1px solid var(--color-line)', borderRadius: 12, fontSize: 13 },
  labelStyle: { color: 'var(--color-muted)' },
}
const tickTime = (range: Range) => (ts: string) =>
  range === '24' ? ts.slice(11, 16) : new Date(ts).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })

export function BinIndex() {
  const { overview, loading } = useDevice()
  if (loading) return <Skeleton className="h-96" />
  const m = overview?.bins?.find((b) => b.monitored)
  if (m) return <Navigate to={`/thung/${m.id}`} replace />
  return (
    <Card>
      <Empty icon={Lock} title="Chưa có thùng nào gắn cảm biến">Gắn cảm biến độ đầy và cân vào một thùng để xem chi tiết.</Empty>
    </Card>
  )
}

export function BinDetail() {
  const id = Number(useParams().id)
  const { overview: o, device } = useDevice()
  const [range, setRange] = useState<Range>('24')
  const [confirm, setConfirm] = useState(false)
  const toast = useToast()
  const qc = useQueryClient()
  const hours = Number(range)
  const bin = o?.bins?.find((b) => b.id === id)
  const fill = o?.fill?.bin_id === id ? o.fill : null

  const fillQ = useQuery({
    queryKey: ['fill', device, id, hours],
    queryFn: () => api.fillHistory(device!, id, hours),
    enabled: !!device && !!bin?.monitored,
    refetchInterval: 60000,
  })
  const wQ = useQuery({
    queryKey: ['wseries', device, hours],
    queryFn: () => api.weightSeries(device!, hours, range === '24' ? 'hour' : 'day'),
    enabled: !!device && !!bin?.monitored,
    refetchInterval: 60000,
  })
  const emptiesQ = useQuery({
    queryKey: ['empties', device, id],
    queryFn: () => api.empties(device!, id),
    enabled: !!device && !!bin?.monitored,
  })
  const empty = useMutation({
    mutationFn: () => api.markEmpty(device!, id),
    onSuccess: () => {
      toast(true, 'Đã ghi nhận đổ thùng. Số lượt và độ đầy đếm lại từ 0.')
      qc.invalidateQueries({ queryKey: ['empties'] })
      qc.invalidateQueries({ queryKey: ['fill'] })
    },
    onError: (e) => toast(false, e.message),
  })

  const eta = useMemo(() => fullEta(fillQ.data, fill?.full_pct ?? 95), [fillQ.data, fill?.full_pct])
  const bars = useMemo(
    () => (wQ.data?.per_bucket ?? []).filter((r) => r.bin_id === id).map((r) => ({ k: r.k, n: r.n })),
    [wQ.data, id],
  )

  if (!o) return <Skeleton className="h-96" />
  if (!bin) return <Card><Empty icon={Inbox} title={`Không có thùng ${id}`} /></Card>
  if (!bin.monitored)
    return (
      <>
        <Link to="/" className="mb-4 inline-flex min-h-11 items-center gap-1 text-sm font-medium text-muted hover:text-ink">
          <ArrowLeft aria-hidden size={16} /> Tổng quan
        </Link>
        <Card>
          <Empty icon={Lock} title={`Thùng ${bin.name} chưa lắp cảm biến`}>
            Thùng này chưa lắp cảm biến độ đầy và cân nên chưa có số liệu chi tiết (_). Hôm nay: {bin.today} lượt.
          </Empty>
        </Card>
      </>
    )

  const isScale = o.scale_bin === id
  return (
    <>
      <Link to="/" className="mb-4 inline-flex min-h-11 items-center gap-1 text-sm font-medium text-muted hover:text-ink">
        <ArrowLeft aria-hidden size={16} /> Tổng quan
      </Link>
      <PageTitle title={`Thùng ${bin.name}`} kicker={`Thùng ${bin.id} · có cảm biến độ đầy${isScale ? ' và cân' : ''}`}>
        <Button variant="primary" icon={PackageCheck} loading={empty.isPending} onClick={() => setConfirm(true)}>
          Đã đổ thùng
        </Button>
      </PageTitle>

      <div className="grid gap-4 md:grid-cols-3 md:gap-6">
        <Card className="flex items-center gap-6">
          <BinIllustration className="h-56 w-44" pct={fill?.fresh ? fill.pct : null} level={fill?.level} accent={binAccent(bin.id)} />
          <div>
            <Badge tone={levelTone(fill?.level ?? null)} dot>{levelText(fill)}</Badge>
            <p className="tabular mt-3 font-serif text-5xl font-semibold">{pct(fill?.fresh ? fill.pct : null)}</p>
            <p className="mt-1 text-xs text-muted">Vạch đứt: ngưỡng sắp đầy {fill?.warn_pct ?? 80}%</p>
          </div>
        </Card>
        <Card>
          <CardTitle icon={Clock}>Dự kiến đầy</CardTitle>
          <p className="font-serif text-3xl font-semibold">{eta}</p>
          <p className="mt-2 text-xs text-muted">Ước tính theo tốc độ rác tăng trong khoảng thời gian đang xem.</p>
        </Card>
        <Card>
          <CardTitle icon={isScale ? Scale : Trash2}>{isScale ? 'Khối lượng trong thùng' : 'Từ lần đổ trước'}</CardTitle>
          <p className="tabular font-serif text-3xl font-semibold">{isScale ? grams(o.weight?.grams) : `${bin.since_empty} lượt`}</p>
          <p className="mt-2 text-xs text-muted">
            {bin.since_empty} lượt rác · đổ lần cuối {bin.last_empty ? ago(bin.last_empty) : 'chưa ghi nhận'}
          </p>
        </Card>
      </div>

      <div className="mt-8 flex items-center justify-between">
        <h2 className="font-serif text-2xl font-semibold">Theo thời gian</h2>
        <Segmented label="Khoảng thời gian" value={range} onChange={setRange} options={[{ value: '24', label: '24 giờ' }, { value: '168', label: '7 ngày' }]} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2 lg:gap-6">
        <Card>
          <CardTitle icon={Gauge}>Độ đầy (%)</CardTitle>
          <ChartBox loading={fillQ.isPending} empty={!fillQ.data?.length}>
            <AreaChart data={fillQ.data}>
              <CartesianGrid stroke="var(--color-line)" vertical={false} />
              <XAxis dataKey="ts" tickFormatter={tickTime(range)} tick={axis} minTickGap={40} stroke="var(--color-line)" />
              <YAxis domain={[0, 100]} tick={axis} width={36} stroke="var(--color-line)" />
              <ReferenceLine y={fill?.warn_pct ?? 80} stroke="var(--color-warn)" strokeDasharray="4 4" />
              <Tooltip {...tooltipStyle} labelFormatter={(l) => dateTime(String(l))} formatter={(v) => [pct(Number(v)), 'Độ đầy']} />
              <Area type="monotone" dataKey="pct" stroke="var(--color-chart-1)" fill="var(--color-chart-1)" fillOpacity={0.15} strokeWidth={2} isAnimationActive={false} />
            </AreaChart>
          </ChartBox>
        </Card>
        {isScale && (
          <Card>
            <CardTitle icon={Scale}>Khối lượng (g)</CardTitle>
            <ChartBox loading={wQ.isPending} empty={!wQ.data?.samples.length}>
              <AreaChart data={wQ.data?.samples}>
                <CartesianGrid stroke="var(--color-line)" vertical={false} />
                <XAxis dataKey="ts" tickFormatter={tickTime(range)} tick={axis} minTickGap={40} stroke="var(--color-line)" />
                <YAxis tick={axis} width={48} stroke="var(--color-line)" />
                <Tooltip {...tooltipStyle} labelFormatter={(l) => dateTime(String(l))} formatter={(v) => [grams(Number(v)), 'Khối lượng']} />
                <Area type="stepAfter" dataKey="grams" stroke="var(--color-chart-2)" fill="var(--color-chart-2)" fillOpacity={0.15} strokeWidth={2} isAnimationActive={false} />
              </AreaChart>
            </ChartBox>
          </Card>
        )}
        <Card className="lg:col-span-2">
          <CardTitle>Số lượt rác {range === '24' ? 'theo giờ' : 'theo ngày'}</CardTitle>
          <ChartBox loading={wQ.isPending} empty={!bars.length} height={200}>
            <BarChart data={bars}>
              <CartesianGrid stroke="var(--color-line)" vertical={false} />
              <XAxis dataKey="k" tickFormatter={(k: string) => (range === '24' ? `${k.slice(11, 13)}h` : `${k.slice(8, 10)}/${k.slice(5, 7)}`)} tick={axis} stroke="var(--color-line)" />
              <YAxis allowDecimals={false} tick={axis} width={30} stroke="var(--color-line)" />
              <Tooltip {...tooltipStyle} cursor={{ fill: 'var(--color-sunken)' }} formatter={(v) => [num(Number(v)), 'Lượt']} />
              <Bar dataKey="n" fill="var(--color-chart-1)" radius={[6, 6, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ChartBox>
        </Card>
      </div>

      <h2 className="mt-10 mb-4 font-serif text-2xl font-semibold">Các lần đổ thùng</h2>
      <Card flush className="p-2">
        {emptiesQ.data?.length ? (
          <ul className="divide-y divide-line">
            {emptiesQ.data.map((x) => (
              <li key={x.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 p-3 text-sm">
                <span className="w-32 font-medium">{dateTime(x.ts)}</span>
                <span className="tabular text-muted">{x.items} lượt</span>
                {x.weight_g !== null && <span className="tabular text-muted">{grams(x.weight_g)}</span>}
                {x.fill_pct !== null && <span className="tabular text-muted">đầy {pct(x.fill_pct)}</span>}
                <span className="ml-auto"><Badge>{x.by === 'auto' ? 'Tự phát hiện' : 'Người dùng bấm'}</Badge></span>
              </li>
            ))}
          </ul>
        ) : (
          <Empty icon={PackageCheck} title="Chưa có lần đổ thùng nào">Sau khi đổ rác, bấm "Đã đổ thùng" để bắt đầu đếm lại.</Empty>
        )}
      </Card>

      <Confirm
        open={confirm}
        title="Xác nhận đã đổ thùng?"
        confirmLabel="Đã đổ thùng"
        onConfirm={() => empty.mutate()}
        onClose={() => setConfirm(false)}
      >
        Hệ thống ghi lại lần đổ này ({bin.since_empty} lượt{isScale ? `, ${grams(o.weight?.grams)}` : ''}) rồi đếm lại từ 0.
      </Confirm>
    </>
  )
}

function ChartBox({ loading, empty, children, height = 240 }: { loading: boolean; empty: boolean; children: React.ReactElement; height?: number }) {
  if (loading) return <div style={{ height }}><Skeleton className="size-full" /></div>
  if (empty) return <p className="grid place-items-center text-sm text-muted" style={{ height }}>Chưa có dữ liệu trong khoảng này</p>
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer>
    </div>
  )
}

/** Từ các mẫu % đầy từ lần đổ gần nhất: tốc độ tăng %/giờ -> còn bao lâu tới ngưỡng đầy. */
function fullEta(samples: { ts: string; pct: number }[] | undefined, fullPct: number) {
  if (!samples || samples.length < 2) return '—'
  let start = 0
  for (let i = 1; i < samples.length; i++) if (samples[i].pct < samples[i - 1].pct - 30) start = i   // sau lần đổ cuối
  const s = samples.slice(start)
  if (s.length < 2) return '—'
  const a = s[0], b = s[s.length - 1]
  if (b.pct >= fullPct) return 'Đã đầy'
  const h = (new Date(b.ts).getTime() - new Date(a.ts).getTime()) / 3.6e6
  const rate = (b.pct - a.pct) / h
  if (!(rate > 0.05)) return 'Chưa đủ dữ liệu'
  const left = (fullPct - b.pct) / rate
  return left < 1 ? 'Dưới 1 giờ' : left < 48 ? `~${Math.round(left)} giờ` : `~${Math.round(left / 24)} ngày`
}
