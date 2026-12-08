import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { BarChart3 } from 'lucide-react'
import { api } from '../lib/api'
import { classVi, num, pct } from '../lib/format'
import { Card, CardTitle, Empty, inputCls, PageTitle, Skeleton } from '../components/ui'

const axis = { fontSize: 12, fill: 'var(--color-muted)' }
const tooltipStyle = {
  contentStyle: { background: 'var(--color-surface)', border: '1px solid var(--color-line)', borderRadius: 12, fontSize: 13 },
  labelStyle: { color: 'var(--color-muted)' },
  cursor: { fill: 'var(--color-sunken)' },
}
const PALETTE = ['var(--color-chart-1)', 'var(--color-chart-2)', 'var(--color-chart-3)', 'var(--color-chart-4)']

export function Stats() {
  const [date, setDate] = useState('')
  const q = useQuery({ queryKey: ['stats', date], queryFn: () => api.stats(date || undefined), refetchInterval: 15000 })
  const s = q.data

  return (
    <>
      <PageTitle title="Thống kê" kicker={date ? `Ngày ${new Date(date).toLocaleDateString('vi-VN')}` : 'Toàn bộ thời gian'}>
        <div className="flex items-center gap-2">
          <input aria-label="Chọn ngày" type="date" className={inputCls} value={date} onChange={(e) => setDate(e.target.value)} />
          {date && <button onClick={() => setDate('')} className="min-h-11 cursor-pointer rounded-xl px-3 text-sm font-medium text-moss hover:bg-sunken">Tất cả</button>}
        </div>
      </PageTitle>

      {q.isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-28" />)}</div>
      ) : !s || s.total === 0 ? (
        <Card><Empty icon={BarChart3} title="Chưa có dữ liệu">Khi có rác được phân loại, số liệu sẽ hiện ở đây.</Empty></Card>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Kpi label="Tổng lượt" value={num(s.total)} />
            <Kpi
              label="Độ chính xác (theo phản hồi)"
              value={pct(((s.total - s.reject - s.error - s.wrong) / Math.max(1, s.total - s.reject - s.error)) * 100)}
              note={`${s.wrong} lượt bị báo sai loại`}
            />
            <Kpi label="Không chắc chắn" value={pct((s.uncertain / s.total) * 100)} note={`${s.uncertain} lượt vào thùng mặc định`} />
            <Kpi label="Từ chối / lỗi kẹt" value={`${s.reject} / ${s.error}`} note={`xử lý trung bình ${num(s.avg_total_ms)} ms`} />
          </div>

          <div className="mt-6 grid gap-4 lg:grid-cols-2 lg:gap-6">
            {!date && (
              <Card className="lg:col-span-2">
                <CardTitle>Số lượt theo ngày (14 ngày gần nhất)</CardTitle>
                <Chart height={220}>
                  <BarChart data={[...s.by_day].reverse()}>
                    <CartesianGrid stroke="var(--color-line)" vertical={false} />
                    <XAxis dataKey="k" tickFormatter={(k: string) => `${k.slice(8, 10)}/${k.slice(5, 7)}`} tick={axis} stroke="var(--color-line)" />
                    <YAxis allowDecimals={false} tick={axis} width={30} stroke="var(--color-line)" />
                    <Tooltip {...tooltipStyle} formatter={(v) => [num(Number(v)), 'Lượt']} />
                    <Bar dataKey="n" fill="var(--color-chart-1)" radius={[6, 6, 0, 0]} isAnimationActive={false} />
                  </BarChart>
                </Chart>
              </Card>
            )}
            <Card>
              <CardTitle>Theo loại rác</CardTitle>
              <HBars rows={s.by_class.filter((r) => r.k !== 'none').map((r) => ({ label: classVi(r.k), n: r.n }))} />
            </Card>
            <Card>
              <CardTitle>Theo thùng</CardTitle>
              <HBars rows={s.by_bin.map((r) => ({ label: r.k, n: r.n }))} />
            </Card>
            <Card className="lg:col-span-2">
              <CardTitle>Giờ cao điểm</CardTitle>
              <Chart height={200}>
                <BarChart data={hours(s.by_hour)}>
                  <CartesianGrid stroke="var(--color-line)" vertical={false} />
                  <XAxis dataKey="h" tickFormatter={(h: string) => `${h}h`} tick={axis} stroke="var(--color-line)" interval={2} />
                  <YAxis allowDecimals={false} tick={axis} width={30} stroke="var(--color-line)" />
                  <Tooltip {...tooltipStyle} labelFormatter={(h) => `${h}:00 – ${h}:59`} formatter={(v) => [num(Number(v)), 'Lượt']} />
                  <Bar dataKey="n" radius={[4, 4, 0, 0]} isAnimationActive={false}>
                    {hours(s.by_hour).map((r, i) => <Cell key={i} fill={r.peak ? 'var(--color-chart-2)' : 'var(--color-chart-3)'} />)}
                  </Bar>
                </BarChart>
              </Chart>
            </Card>
          </div>
        </>
      )}
    </>
  )
}

function hours(rows: { k: string; n: number }[]) {
  const m = new Map(rows.map((r) => [r.k, r.n]))
  const out = Array.from({ length: 24 }, (_, i) => ({ h: String(i).padStart(2, '0'), n: m.get(String(i).padStart(2, '0')) ?? 0, peak: false }))
  const max = Math.max(...out.map((r) => r.n))
  out.forEach((r) => (r.peak = max > 0 && r.n === max))
  return out
}

function Kpi({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <Card>
      <p className="text-xs font-medium text-muted">{label}</p>
      <p className="tabular mt-2 font-serif text-3xl font-semibold">{value}</p>
      {note && <p className="mt-1 text-xs text-muted">{note}</p>}
    </Card>
  )
}

/** Thanh ngang có nhãn + số ngay trên thanh: đọc được không cần chú giải, không chỉ dựa vào màu. */
function HBars({ rows }: { rows: { label: string; n: number }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.n))
  const total = rows.reduce((a, r) => a + r.n, 0)
  return (
    <ul className="space-y-3">
      {rows.map((r, i) => (
        <li key={r.label}>
          <div className="mb-1 flex justify-between text-sm">
            <span>{r.label}</span>
            <span className="tabular text-muted">{r.n} · {pct((r.n / Math.max(1, total)) * 100)}</span>
          </div>
          <div className="h-2.5 overflow-hidden rounded-full bg-sunken">
            <div className="h-full rounded-full" style={{ width: `${(r.n / max) * 100}%`, background: PALETTE[i % PALETTE.length] }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

function Chart({ height, children }: { height: number; children: React.ReactElement }) {
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer>
    </div>
  )
}
