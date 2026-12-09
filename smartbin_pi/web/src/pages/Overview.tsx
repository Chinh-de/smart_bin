import { Link } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, ArrowRight, Camera, CircleCheck, Download, Inbox, Scale, Sparkles, Video, VideoOff } from 'lucide-react'
import { api } from '../lib/api'
import { useDevice } from '../lib/device'
import { grams, pct, RESULT_VI, time } from '../lib/format'
import { Badge, Button, Card, CardTitle, Empty, PageTitle, Skeleton } from '../components/ui'
import { useToast } from '../components/toast'
import { BinCard } from '../components/bins'
import { ClassTag } from '../components/trash'
import { EventRow } from './History'

function greeting() {
  const h = new Date().getHours()
  return h < 11 ? 'Chào buổi sáng' : h < 14 ? 'Chào buổi trưa' : h < 18 ? 'Chào buổi chiều' : 'Chào buổi tối'
}

export function Overview() {
  const { overview: o, loading, device } = useDevice()
  const recent = useQuery({
    queryKey: ['events', device, 'recent'],
    queryFn: () => api.events({ device, limit: 6 }),
    enabled: !!device,
    refetchInterval: 3000,
  })

  const online = !!o?.online
  useEffect(() => {          // mở / tải lại trang chủ: bảo thùng rác git fetch ngay để biết có bản firmware mới
    if (device && online) api.command(device, { cmd: 'fetch' }).catch(() => {})
  }, [device, online])
  const cfg = useQuery({ queryKey: ['config', device], queryFn: () => api.config(device!), enabled: !!device, refetchInterval: 3000 })
  const streamOn = String(cfg.data?.values?.['hw.stream_on'] ?? '1') !== '0'
  const streamAvail = cfg.data?.values != null && 'hw.stream_on' in cfg.data.values

  if (loading) return <OverviewSkeleton />
  if (!o?.device)
    return (
      <>
        <PageTitle title="Tổng quan" />
        <Card>
          <Empty icon={Inbox} title="Chưa có thùng rác nào kết nối">
            Bật thùng rác (chạy main.py trên Raspberry Pi) và kiểm tra server_url trong config/app.json trỏ đúng địa chỉ máy này.
          </Empty>
        </Card>
      </>
    )

  const monitored = o.bins?.find((b) => b.monitored)
  const fill = o.fill
  const alert = monitored && fill?.fresh && (fill.level === 'warn' || fill.level === 'full')

  return (
    <>
      <PageTitle title={greeting()} kicker={new Date().toLocaleDateString('vi-VN', { weekday: 'long', day: 'numeric', month: 'long' })}>
        <p className="text-sm text-muted">
          Hôm nay: <span className="tabular font-semibold text-ink">{o.today?.ok ?? 0}</span> lượt rác đã phân loại
        </p>
      </PageTitle>

      {o.online && o.firmware?.latest && o.firmware.sha && o.firmware.latest !== o.firmware.sha && (
        <Link
          to="/cai-dat/ky-thuat"
          className="mb-6 flex items-center gap-3 rounded-2xl border border-warn/30 bg-warn-soft p-4 text-warn transition-opacity hover:opacity-90"
        >
          <Download aria-hidden size={20} className="shrink-0" />
          <span className="flex-1 text-sm">
            <b>Có bản firmware mới</b> trên nhánh {o.firmware.branch}: thùng đang chạy <code>{o.firmware.sha}</code>, mới nhất là <code>{o.firmware.latest}</code>. Vào Cài đặt → Kỹ thuật để cập nhật.
          </span>
          <ArrowRight aria-hidden size={18} />
        </Link>
      )}

      {alert && (
        <Link
          to={`/thung/${monitored.id}`}
          className={`mb-6 flex items-center gap-3 rounded-2xl border p-4 transition-opacity hover:opacity-90 ${fill.level === 'full' ? 'border-bad/30 bg-bad-soft text-bad' : 'border-warn/30 bg-warn-soft text-warn'}`}
        >
          <AlertTriangle aria-hidden size={20} className="shrink-0" />
          <span className="flex-1 text-sm">
            <b>Thùng {monitored.name} {fill.level === 'full' ? 'đã đầy' : 'sắp đầy'}</b> ({pct(fill.pct)}). Đổ thùng rồi bấm "Đã đổ thùng".
          </span>
          <ArrowRight aria-hidden size={18} />
        </Link>
      )}

      <section className="mb-10">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-2">
          <h2 className="font-serif text-2xl font-semibold">Các thùng</h2>
          {monitored && <p className="text-sm text-muted">Đang gắn cảm biến: <span className="font-medium text-ink">thùng {monitored.id} · {monitored.name}</span></p>}
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {o.bins?.map((b) => <BinCard key={b.id} bin={b} fill={b.monitored ? fill : null} grams={b.id === o.scale_bin ? o.weight?.grams : null} />)}
        </div>
        <p className="mt-3 text-xs text-muted">Mỗi thùng đều có cảm biến độ đầy và cân. Dấu _ là thùng chưa lắp cảm biến (hiện chỉ đếm số lượt rác thả vào).</p>
      </section>

      <div className="grid gap-4 lg:grid-cols-3 lg:gap-6">
        <Card flush className="lg:col-span-2">
          <div className="relative aspect-video bg-[#171c18]">
            {streamOn && (o.live || o.online) ? (
              <LiveVideo device={o.device} live={!!o.live} />
            ) : (
              <div className="grid size-full place-items-center text-center text-sm text-[#c9cfc3]">
                <div>
                  <Camera aria-hidden size={28} className="mx-auto mb-2" />
                  {streamOn ? 'Camera chưa phát hình' : 'Đã tắt gửi video (máy vẫn nhận diện bình thường)'}
                </div>
              </div>
            )}
            {o.live && streamOn && <span className="absolute left-3 top-3"><Badge tone="bad" dot>Trực tiếp</Badge></span>}
            {streamAvail && o.online && <span className="absolute right-3 top-3"><StreamToggle device={o.device} on={streamOn} /></span>}
          </div>
          <LatestResult />
        </Card>

        <div className="grid gap-4 lg:gap-6">
          <WeightCard />
          <Card>
            <CardTitle icon={CircleCheck}>Hôm nay</CardTitle>
            <dl className="grid grid-cols-3 gap-2">
              <Stat label="Tổng lượt" value={o.today?.total ?? 0} />
              <Stat label="Phân loại" value={o.today?.ok ?? 0} />
              <Stat label="Lỗi kẹt" value={o.today?.error ?? 0} tone={o.today?.error ? 'bad' : undefined} />
            </dl>
          </Card>
        </div>
      </div>

      <section className="mt-10">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-serif text-2xl font-semibold">Vừa nhận diện</h2>
          <Link to="/lich-su" className="flex min-h-11 items-center gap-1 text-sm font-medium text-moss hover:underline">
            Xem tất cả <ArrowRight aria-hidden size={16} />
          </Link>
        </div>
        <Card flush className="p-2">
          {recent.isPending ? (
            <div className="space-y-2 p-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-14" />)}</div>
          ) : recent.data?.length ? (
            <ul className="divide-y divide-line">{recent.data.map((e) => <EventRow key={e.event_id} e={e} />)}</ul>
          ) : (
            <Empty icon={Inbox} title="Chưa có lượt nào">Đặt rác lên khay, kết quả sẽ hiện ở đây.</Empty>
          )}
        </Card>
      </section>
    </>
  )
}

function LatestResult() {
  const e = useDevice().overview?.latest
  if (!e) return <p className="p-5 text-sm text-muted">Chưa có lượt nhận diện nào.</p>
  return (
    <Link to={`/lich-su/${e.event_id}`} className="flex items-center gap-4 p-5 transition-colors hover:bg-sunken">
      <Sparkles aria-hidden size={20} className="shrink-0 text-moss" />
      <div className="min-w-0 flex-1">
        <p className="text-xs text-muted">Vừa nhận diện lúc {time(e.ts)}</p>
        <p className="truncate font-medium">
          {e.result === 'BIN' ? (
            <>
              {e.top_class ? <ClassTag cls={e.top_class} /> : '—'} <span className="text-muted">→ thùng {e.bin_name}</span>
            </>
          ) : (
            RESULT_VI[e.result]
          )}
        </p>
      </div>
      {e.top_prob !== null && e.result === 'BIN' && <span className="tabular text-sm font-semibold">{pct(e.top_prob * 100)}</span>}
    </Link>
  )
}

function WeightCard() {
  const o = useDevice().overview
  const w = o?.weight
  const bin = o?.bins?.find((b) => b.id === o?.scale_bin)
  return (
    <Card>
      <CardTitle
        icon={Scale}
        right={w && w.calibrated ? <Badge tone={w.stable ? 'good' : 'neutral'} dot>{w.stable ? 'Ổn định' : 'Đang đo'}</Badge> : null}
      >
        Cân {bin ? `thùng ${bin.name}` : ''}
      </CardTitle>
      {!w ? (
        <p className="text-sm text-muted">Cân không gửi số đo. Kiểm tra dây HX711 hoặc chạy main.py không có --no-scale.</p>
      ) : !w.calibrated ? (
        <p className="text-sm text-warn">Cân chưa hiệu chuẩn. Vào Cài đặt → Kỹ thuật để hiệu chuẩn.</p>
      ) : (
        <>
          <p className="tabular font-serif text-5xl font-semibold tracking-tight" aria-live="polite">
            {grams(w.grams)}
          </p>
          <p className="mt-2 text-xs text-muted">Tổng khối lượng rác trong thùng có cân</p>
        </>
      )}
    </Card>
  )
}

function Stat({ label, value, tone }: { label: string; value: number; tone?: 'bad' }) {
  return (
    <div className="rounded-xl bg-sunken p-3">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className={`tabular mt-1 text-2xl font-semibold ${tone === 'bad' ? 'text-bad' : ''}`}>{value}</dd>
    </div>
  )
}

function OverviewSkeleton() {
  return (
    <div aria-busy className="space-y-6">
      <Skeleton className="h-12 w-64" />
      <div className="grid gap-6 lg:grid-cols-3">
        <Skeleton className="aspect-video lg:col-span-2" />
        <Skeleton className="h-full min-h-48" />
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-40" />)}</div>
    </div>
  )
}

/** Ảnh MJPEG: mỗi lần nối dùng địa chỉ mới (trình duyệt hay dùng lại khung cũ đã lưu -> đứng hình);
    chưa thấy trực tiếp thì nối lại mỗi 5 s. */
function LiveVideo({ device, live }: { device: string; live: boolean }) {
  const [conn, setConn] = useState(() => Date.now())
  useEffect(() => {
    if (live) return
    const t = setInterval(() => setConn(Date.now()), 5000)
    return () => clearInterval(t)
  }, [live])
  return <img key={conn} src={`/stream/${device}.mjpg?t=${conn}`} alt="Hình trực tiếp từ camera buồng chụp" className="size-full object-contain" />
}

function StreamToggle({ device, on }: { device: string; on: boolean }) {
  const toast = useToast()
  const qc = useQueryClient()
  const m = useMutation({
    mutationFn: () => api.setConfig(device, { 'hw.stream_on': on ? 0 : 1 }),
    onSuccess: () => {
      toast(true, on ? 'Đang tắt gửi video…' : 'Đang bật gửi video…')
      setTimeout(() => qc.invalidateQueries({ queryKey: ['config'] }), 1500)
    },
    onError: (e) => toast(false, e.message),
  })
  return (
    <Button icon={on ? VideoOff : Video} loading={m.isPending} onClick={() => m.mutate()}>
      {on ? 'Tắt video' : 'Bật video'}
    </Button>
  )
}
