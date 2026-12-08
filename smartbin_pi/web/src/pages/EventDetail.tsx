import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Flag, ImageOff, Undo2 } from 'lucide-react'
import { api } from '../lib/api'
import { CLASS_VI, classVi, dateTime, grams, num, pct, RESULT_VI } from '../lib/format'
import { Badge, Button, Card, CardTitle, inputCls, Skeleton } from '../components/ui'
import { useToast } from '../components/toast'
import { resultBadge } from './History'

export function EventDetail() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery({ queryKey: ['event', id], queryFn: () => api.event(id) })
  const [picking, setPicking] = useState(false)
  const [cls, setCls] = useState('')
  const m = useMutation({
    mutationFn: (c: string | null) => api.correct(id, c),
    onSuccess: (_, c) => {
      toast(true, c ? `Đã ghi nhận: đúng ra là ${classVi(c)}. Cảm ơn bạn!` : 'Đã bỏ đánh dấu sai loại')
      setPicking(false)
      qc.invalidateQueries({ queryKey: ['event', id] })
      qc.invalidateQueries({ queryKey: ['events'] })
      qc.invalidateQueries({ queryKey: ['stats'] })
    },
    onError: (e) => toast(false, e.message),
  })

  const back = (
    <Link to="/lich-su" className="mb-4 inline-flex min-h-11 items-center gap-1 text-sm font-medium text-muted hover:text-ink">
      <ArrowLeft aria-hidden size={16} /> Lịch sử
    </Link>
  )
  if (q.isPending) return <>{back}<Skeleton className="h-96" /></>
  if (q.error || !q.data) return <>{back}<p className="text-bad">Không tìm thấy lượt này.</p></>
  const e = q.data
  const wrong = e.corrected_class && e.corrected_class !== e.top_class

  return (
    <>
      {back}
      <header className="mb-6 flex flex-wrap items-center gap-3">
        <h1 className="font-serif text-3xl font-semibold sm:text-4xl">
          {e.result === 'BIN' ? classVi(e.top_class) : RESULT_VI[e.result]}
        </h1>
        {resultBadge(e)}
      </header>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card flush className="lg:col-span-3">
          {e.image_path ? (
            <img src={`/uploads/${e.image_path}`} alt={`Ảnh vật lúc nhận diện: ${classVi(e.top_class)}`} className="w-full bg-sunken object-contain" />
          ) : (
            <div className="grid aspect-video place-items-center bg-sunken text-muted"><ImageOff aria-hidden /></div>
          )}
        </Card>
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardTitle>Kết quả</CardTitle>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
              <dt className="text-muted">Thời gian</dt><dd>{dateTime(e.ts)}</dd>
              <dt className="text-muted">Thùng</dt><dd>{e.bin_name ?? '—'}</dd>
              <dt className="text-muted">Cân sau lượt</dt><dd className="tabular">{grams(e.weight_g)}</dd>
              <dt className="text-muted">Xử lý</dt><dd className="tabular">{num(e.total_ms)} ms</dd>
            </dl>
            {e.message && <p className="mt-4 rounded-xl bg-sunken p-3 text-sm text-muted">{e.message}</p>}
          </Card>
          {e.top3 && e.top3.length > 0 && (
            <Card>
              <CardTitle>Model đoán</CardTitle>
              <ul className="space-y-3">
                {e.top3.map(([c, p]) => (
                  <li key={c}>
                    <div className="mb-1 flex justify-between text-sm"><span>{classVi(c)}</span><span className="tabular font-medium">{pct(p * 100)}</span></div>
                    <div className="h-2 overflow-hidden rounded-full bg-sunken"><div className="h-full rounded-full bg-moss" style={{ width: `${p * 100}%` }} /></div>
                  </li>
                ))}
              </ul>
            </Card>
          )}
          {e.result === 'BIN' && (
            <Card>
              <CardTitle icon={Flag}>Phân loại có đúng không?</CardTitle>
              {wrong ? (
                <div className="space-y-3">
                  <p className="text-sm">Bạn đã báo đúng ra là <Badge tone="warn">{classVi(e.corrected_class)}</Badge></p>
                  <Button variant="ghost" icon={Undo2} loading={m.isPending} onClick={() => m.mutate(null)}>Bỏ đánh dấu</Button>
                </div>
              ) : picking ? (
                <form className="space-y-3" onSubmit={(ev) => { ev.preventDefault(); if (cls) m.mutate(cls) }}>
                  <label htmlFor="cls" className="text-sm font-medium">Đúng ra là loại nào?</label>
                  <select id="cls" className={inputCls} value={cls} onChange={(ev) => setCls(ev.target.value)} required>
                    <option value="">Chọn loại rác…</option>
                    {Object.entries(CLASS_VI).filter(([k]) => k !== 'none' && k !== e.top_class).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                  </select>
                  <div className="flex gap-2">
                    <Button type="submit" variant="primary" loading={m.isPending} disabled={!cls}>Gửi</Button>
                    <Button type="button" variant="ghost" onClick={() => setPicking(false)}>Huỷ</Button>
                  </div>
                </form>
              ) : (
                <div className="space-y-3">
                  <p className="text-sm text-muted">Nếu máy nhận sai, báo lại để thống kê độ chính xác thật và dùng ảnh này dạy lại model.</p>
                  <Button icon={Flag} onClick={() => setPicking(true)}>Sai loại</Button>
                </div>
              )}
            </Card>
          )}
        </div>
      </div>
    </>
  )
}
