import { useEffect, useMemo, useState } from 'react'
import { NavLink, Navigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, ChevronDown, CircleDashed, Cpu, Download, Home, Loader2, Ruler, Save, Scale, SlidersHorizontal, XCircle } from 'lucide-react'
import { api, type ConfigField, type FirmwareStep } from '../lib/api'
import { useDevice } from '../lib/device'
import { classVi, dateTime, num } from '../lib/format'
import { getTheme, setTheme, type Theme } from '../lib/theme'
import { Badge, Button, Card, CardTitle, Confirm, cx, Empty, Field, inputCls, PageTitle, Segmented, Skeleton } from '../components/ui'
import { useToast } from '../components/toast'

const TABS = [
  { id: 'chung', label: 'Chung' },
  { id: 'ky-thuat', label: 'Kỹ thuật' },
]

export function Settings() {
  const tab = useParams().tab ?? 'chung'
  if (!TABS.some((t) => t.id === tab)) return <Navigate to="/cai-dat" replace />
  return (
    <>
      <PageTitle title="Cài đặt" />
      <nav aria-label="Mục cài đặt" className="mb-6 flex gap-1 border-b border-line">
        {TABS.map((t) => (
          <NavLink
            key={t.id}
            to={t.id === 'chung' ? '/cai-dat' : `/cai-dat/${t.id}`}
            end
            className={({ isActive }) =>
              cx('-mb-px flex min-h-11 items-center border-b-2 px-4 text-sm font-medium', isActive ? 'border-moss text-moss' : 'border-transparent text-muted hover:text-ink')
            }
          >
            {t.label}
          </NavLink>
        ))}
      </nav>
      {tab === 'chung' ? <General /> : <Technical />}
    </>
  )
}

const isClassify = (k: string) => k.startsWith('map.') || k === 'cls.confident_threshold'
const notClassify = (k: string) => !isClassify(k)

/* ---------------- Chung ---------------- */
function General() {
  const [theme, setT] = useState<Theme>(getTheme())
  const { overview, setDevice } = useDevice()
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card>
        <CardTitle>Giao diện</CardTitle>
        <Segmented
          label="Giao diện"
          value={theme}
          onChange={(t) => { setT(t); setTheme(t) }}
          options={[{ value: 'light', label: 'Sáng' }, { value: 'dark', label: 'Tối' }, { value: 'system', label: 'Theo máy' }]}
        />
      </Card>
      <Card>
        <CardTitle>Thùng rác đang xem</CardTitle>
        {overview?.devices?.length ? (
          <Field label="Thiết bị" htmlFor="dev">
            <select id="dev" className={inputCls} value={overview.device ?? ''} onChange={(e) => setDevice(e.target.value)}>
              {overview.devices.map((d) => <option key={d}>{d}</option>)}
            </select>
          </Field>
        ) : (
          <p className="text-sm text-muted">Chưa có thiết bị nào kết nối.</p>
        )}
      </Card>
      <Card className="lg:col-span-2">
        <CardTitle>Phân loại rác</CardTitle>
        <p className="mb-4 text-sm text-muted">
          Máy chọn loại rác có xác suất cao nhất rồi bỏ vào thùng của loại đó. Nếu xác suất thấp hơn ngưỡng tin cậy thì rác vào thùng &quot;Rác khác&quot;.
        </p>
        <ConfigForm keys={isClassify} confirmText="Đổi cách phân loại rác? Máy áp dụng ngay từ lượt sau." />
      </Card>
      <Card className="lg:col-span-2">
        <CardTitle>Ngưỡng cảnh báo thùng</CardTitle>
        <ConfigForm keys={['fill.warn_pct', 'fill.full_pct']} confirmText="Đổi ngưỡng cảnh báo độ đầy thùng?" />
      </Card>
    </div>
  )
}

/* ---------------- Kỹ thuật ---------------- */
function Technical() {
  return (
    <div className="space-y-6">
      <p className="flex items-start gap-2 rounded-xl bg-warn-soft p-4 text-sm text-warn">
        <AlertTriangle aria-hidden size={18} className="mt-0.5 shrink-0" />
        Các thao tác ở đây thay đổi cách máy chạy. Mỗi thao tác đều hỏi xác nhận trước khi gửi xuống thùng rác.
      </p>
      <Card>
        <CardTitle icon={Home}>Thử servo</CardTitle>
        <ServoTest />
      </Card>
      <Card>
        <CardTitle icon={Ruler}>Siêu âm (giá trị hiện tại)</CardTitle>
        <UltrasonicLive />
      </Card>
      <Card>
        <CardTitle icon={Scale}>Cân</CardTitle>
        <ScaleTools />
      </Card>
      <Card>
        <CardTitle icon={Cpu}>Firmware</CardTitle>
        <Firmware />
      </Card>
      <Card>
        <details className="group">
          <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 text-sm font-semibold text-muted [&::-webkit-details-marker]:hidden">
            <SlidersHorizontal aria-hidden size={16} />
            Thông số thiết bị
            <Badge>Nâng cao</Badge>
            <ChevronDown aria-hidden size={18} className="ml-auto text-muted transition-transform group-open:rotate-180" />
          </summary>
          <div className="mt-4">
            <ConfigForm keys={notClassify} confirmText="Gửi thông số mới xuống thùng rác? Máy áp dụng ngay, lưu vào config/local.json." />
          </div>
        </details>
      </Card>
    </div>
  )
}

function useCommand() {
  const { device } = useDevice()
  const toast = useToast()
  return useMutation({
    mutationFn: (cmd: Record<string, unknown>) => api.command(device!, cmd),
    onSuccess: () => toast(true, 'Đã gửi lệnh. Máy chạy khi đang rảnh (khay trống).'),
    onError: (e) => toast(false, e.message),
  })
}

function ServoTest() {
  const { overview } = useDevice()
  const cmd = useCommand()
  const [ask, setAsk] = useState<null | { label: string; cmd: Record<string, unknown> }>(null)
  return (
    <>
      <div className="flex flex-wrap gap-2">
        {overview?.bins?.map((b) => (
          <Button key={b.id} disabled={!overview.online} onClick={() => setAsk({ label: `Thả vào thùng ${b.name}`, cmd: { cmd: 'bin', bin: b.id } })}>
            Thả thùng {b.id}
          </Button>
        ))}
        <Button icon={Home} disabled={!overview?.online} onClick={() => setAsk({ label: 'Đưa khay về vị trí nghỉ', cmd: { cmd: 'home' } })}>
          Về nghỉ
        </Button>
      </div>
      {!overview?.online && <p className="mt-3 text-sm text-muted">Thùng rác đang mất kết nối.</p>}
      <Confirm open={!!ask} title={`${ask?.label}?`} confirmLabel="Chạy" onConfirm={() => ask && cmd.mutate(ask.cmd)} onClose={() => setAsk(null)}>
        Khay sẽ xoay và lật. Giữ tay và đồ vật tránh xa khay.
      </Confirm>
    </>
  )
}

function UltrasonicLive() {
  const { overview } = useDevice()
  const t = overview?.distance
  const f = overview?.fill
  const fillCm = f?.live_cm ?? f?.distance_cm
  const fillOk = f && f.fresh && fillCm != null
  const rows = [
    {
      name: 'Khay (phát hiện vật)',
      cm: t?.cm,
      note: t ? `ngưỡng có vật < ${t.trigger_cm ?? '?'} cm · khay trống > ${t.clear_cm ?? '?'} cm` : '',
    },
    {
      name: 'Độ đầy thùng',
      cm: fillOk ? fillCm : null,
      note: f ? `trống ${f.empty_cm ?? '?'} cm · đầy ${f.full_cm ?? '?'} cm${f.pct != null ? ` · ${num(f.pct, 1)}% đầy` : ''}` : '',
    },
  ]
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {rows.map((r) => (
        <div key={r.name} className="rounded-xl bg-sunken p-4">
          <p className="text-sm text-muted">{r.name}</p>
          <p className="tabular font-serif text-3xl font-semibold">{r.cm != null ? `${num(r.cm, 1)} cm` : 'không có số'}</p>
          {r.note && <p className="mt-1 text-xs text-muted">{r.note}</p>}
        </div>
      ))}
      <p className="text-xs text-muted md:col-span-2">
        Cập nhật mỗi giây. &quot;Không có số&quot; nghĩa là cảm biến không nhận được tiếng vang, thùng rác mất kết nối hoặc chưa gửi số gần đây (độ đầy chỉ đo khi khay đang chờ vật).
      </p>
    </div>
  )
}

function ScaleTools() {
  const { overview } = useDevice()
  const cmd = useCommand()
  const [g, setG] = useState('')
  const [ask, setAsk] = useState<'tare' | 'calib' | null>(null)
  const w = overview?.weight
  return (
    <div className="grid gap-6 md:grid-cols-2">
      <div className="space-y-3">
        <p className="text-sm text-muted">
          Đang đọc: <span className="tabular font-medium text-ink">{num(w?.live_grams, 1)} g</span> (số tức thời) ·{' '}
          {w?.calibrated ? <Badge tone="good">Đã hiệu chuẩn</Badge> : <Badge tone="warn">Chưa hiệu chuẩn</Badge>}
        </p>
        {w?.msg && <p className={cx('text-sm', w.msg.ok ? 'text-moss' : 'text-bad')}>Lần trước: {w.msg.text}</p>}
        <Button onClick={() => setAsk('tare')} disabled={!overview?.online}>Đặt về 0 (tare)</Button>
        <p className="text-xs text-muted">Làm khi thùng có cân đang trống.</p>
      </div>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); setAsk('calib') }}>
        <Field label="Hiệu chuẩn bằng vật biết khối lượng" htmlFor="calib" hint="Tare trước, đặt vật lên, nhập khối lượng thật (gram).">
          <input id="calib" type="number" min={1} step="any" inputMode="decimal" className={inputCls} value={g} onChange={(e) => setG(e.target.value)} required />
        </Field>
        <Button type="submit" disabled={!overview?.online || !(Number(g) > 0)}>Hiệu chuẩn</Button>
      </form>
      <Confirm
        open={!!ask}
        title={ask === 'tare' ? 'Đặt cân về 0?' : `Hiệu chuẩn với vật ${g} g?`}
        confirmLabel={ask === 'tare' ? 'Đặt về 0' : 'Hiệu chuẩn'}
        onConfirm={() => cmd.mutate(ask === 'tare' ? { cmd: 'scale_tare' } : { cmd: 'scale_calib', grams: Number(g) })}
        onClose={() => setAsk(null)}
      >
        {ask === 'tare' ? 'Chỉ làm khi thùng có cân đang trống, nếu không mọi số cân sau này sẽ lệch.' : 'Vật phải đang nằm yên trên cân.'}
      </Confirm>
    </div>
  )
}

const STEP_VI: Record<string, string> = {
  check: 'Kiểm tra', fetch: 'Tải code', stash: 'Cấu hình riêng', checkout: 'Chuyển phiên bản', pip: 'Cài thư viện',
  selftest: 'Tự kiểm tra', rollback: 'Quay lại bản cũ', restart: 'Khởi động lại',
}

function StepIcon({ s }: { s: FirmwareStep }) {
  if (s.ok === true) return <CheckCircle2 aria-label="xong" size={16} className="text-moss" />
  if (s.ok === false) return <XCircle aria-label="lỗi" size={16} className="text-bad" />
  return <Loader2 aria-label="đang chạy" size={16} className="animate-spin text-muted" />
}

function Firmware() {
  const { device } = useDevice()
  const q = useQuery({ queryKey: ['firmware', device], queryFn: () => api.firmware(device!), enabled: !!device, refetchInterval: 2000 })
  const cmd = useCommand()
  const [ref, setRef] = useState('')
  const [ask, setAsk] = useState(false)
  const v = q.data?.version
  useEffect(() => { if (!ref && v?.branch) setRef(v.branch) }, [v?.branch, ref])
  if (q.isPending) return <Skeleton className="h-32" />
  const job = q.data?.job
  const busy = job && (job.state === 'queued' || job.state === 'running')
  return (
    <div className="space-y-6">
      {v && !v.error ? (
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
          <dt className="text-muted">Đang chạy</dt>
          <dd><span className="font-medium">{v.branch}</span> <code className="rounded bg-sunken px-1.5 py-0.5 text-xs">{v.sha}</code>{v.dirty && <span className="ml-2"><Badge>có cấu hình riêng</Badge></span>}</dd>
          <dt className="text-muted">Thay đổi</dt><dd className="text-pretty">{v.subject}</dd>
          <dt className="text-muted">Ngày</dt><dd>{dateTime(v.date)}</dd>
        </dl>
      ) : (
        <p className="text-sm text-muted">Chưa biết phiên bản (thùng rác chưa gửi heartbeat{v?.error ? `: ${v.error}` : ''}).</p>
      )}

      <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); setAsk(true) }}>
        <div className="min-w-56 flex-1">
          <Field label="Cập nhật sang nhánh" htmlFor="ref">
            <select id="ref" className={inputCls} value={ref} onChange={(e) => setRef(e.target.value)}>
              {(v?.branches ?? []).map((b) => <option key={b}>{b}</option>)}
            </select>
          </Field>
        </div>
        <Button type="submit" variant="primary" icon={Download} disabled={!ref || !!busy || !q.data?.online} loading={!!busy}>
          Cập nhật
        </Button>
      </form>
      <p className="-mt-3 text-xs text-muted">Danh sách nhánh trên GitHub theo lần tải gần nhất của thùng rác.</p>

      {job && (
        <div className="rounded-xl bg-sunken p-4">
          <p className="mb-3 text-sm font-medium">
            {job.state === 'queued' ? 'Đang chờ máy rảnh…' : job.state === 'running' ? 'Đang cập nhật…' : job.state === 'ok' ? 'Cập nhật xong' : 'Cập nhật thất bại, đã quay lại bản cũ'}
            {job.ref && <span className="font-normal text-muted"> → {job.ref}</span>}
          </p>
          <ol className="space-y-2">
            {job.steps.map((s, i) => (
              <li key={i} className="flex items-start gap-2 text-sm">
                <span className="mt-0.5"><StepIcon s={s} /></span>
                <span><span className="font-medium">{STEP_VI[s.step] ?? s.step}:</span> <span className="text-muted">{s.text}</span></span>
              </li>
            ))}
            {job.state === 'queued' && <li className="flex items-center gap-2 text-sm text-muted"><CircleDashed aria-hidden size={16} /> Máy chỉ cập nhật khi khay trống, không có lượt rác đang chạy.</li>}
          </ol>
        </div>
      )}

      {!!q.data?.history.length && (
        <details className="text-sm">
          <summary className="min-h-11 cursor-pointer py-2 font-medium">Lịch sử cập nhật</summary>
          <ul className="mt-2 divide-y divide-line">
            {q.data.history.map((h, i) => {
              const ok = h.status === 'ok'
              const desc = ok
                ? h.log.find((s) => s.step === 'checkout')?.text.replace(/^đã chuyển sang\s+\S+\s*/, '')
                : [...h.log].reverse().find((s) => s.ok === false)?.text
              return (
                <li key={i} className="flex items-start gap-3 py-2">
                  <span className="w-32 shrink-0 text-muted">{dateTime(h.ts)}</span>
                  <span className="min-w-0 flex-1">
                    <span className="font-medium">{h.ref ?? 'không rõ nhánh'}</span>
                    {desc && <span className="block text-pretty text-muted">{desc.replace(/^(\w{7,}):\s*/, '$1 · ')}</span>}
                  </span>
                  <Badge tone={ok ? 'good' : 'bad'}>{ok ? 'Thành công' : 'Thất bại'}</Badge>
                </li>
              )
            })}
          </ul>
        </details>
      )}

      <Confirm
        open={ask}
        title={`Cập nhật firmware sang "${ref}"?`}
        confirmLabel="Cập nhật"
        onConfirm={() => cmd.mutate({ cmd: 'update', ref })}
        onClose={() => setAsk(false)}
      >
        Thùng rác tải code mới, tự kiểm tra rồi khởi động lại (khoảng 1 phút, tạm không nhận rác). Lỗi ở bước nào thì tự quay về bản đang chạy.
      </Confirm>
    </div>
  )
}

/* ---------------- form thông số (dùng chung) ---------------- */
function ConfigForm({ keys, confirmText }: { keys?: string[] | ((k: string) => boolean); confirmText: string }) {
  const { device } = useDevice()
  const toast = useToast()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['config', device], queryFn: () => api.config(device!), enabled: !!device, refetchInterval: 2000 })
  const [draft, setDraft] = useState<Record<string, string>>({})
  const [ask, setAsk] = useState(false)
  const [sentId, setSentId] = useState<string | null>(null)
  const fields = useMemo(() => (q.data?.fields ?? []).filter((f) => !keys || (typeof keys === 'function' ? keys(f.key) : keys.includes(f.key))), [q.data?.fields, keys])
  const groups = useMemo(() => {
    const m = new Map<string, ConfigField[]>()
    fields.forEach((f) => m.set(f.group, [...(m.get(f.group) ?? []), f]))
    return [...m]
  }, [fields])
  const changed = Object.entries(draft).filter(([k, v]) => String(q.data?.values?.[k]) !== v)

  const save = useMutation({
    mutationFn: () => api.setConfig(device!, Object.fromEntries(changed)),
    onSuccess: (r) => setSentId(r.id),
    onError: (e) => toast(false, e.message),
  })
  const result = q.data?.result
  useEffect(() => {
    if (!sentId || !result || result.id !== sentId) return
    setSentId(null)
    if (result.ok) {
      toast(true, 'Máy đã áp dụng thông số mới.')
      setDraft({})
    } else toast(false, `Máy từ chối: ${result.error}`)
    qc.invalidateQueries({ queryKey: ['config'] })
  }, [result, sentId, toast, qc])

  if (q.isPending) return <Skeleton className="h-40" />
  if (!q.data?.fields)
    return <Empty icon={SlidersHorizontal} title="Thùng rác chưa kết nối">Thông số chỉ chỉnh được khi thùng rác đang chạy.</Empty>
  if (!fields.length) return <p className="text-sm text-muted">Thiết bị này không có thông số này (chưa gắn cảm biến độ đầy?).</p>

  return (
    <form onSubmit={(e) => { e.preventDefault(); setAsk(true) }}>
      <div className="space-y-6">
        {groups.map(([g, fs]) => (
          <fieldset key={g}>
            {!Array.isArray(keys) && <legend className="mb-3 text-sm font-semibold">{g}</legend>}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {fs.map((f) => {
                const cur = String(q.data?.values?.[f.key] ?? '')
                const val = draft[f.key] ?? cur
                const id = `f-${f.key}`
                const set = (v: string) => setDraft((d) => ({ ...d, [f.key]: v }))
                return (
                  <Field key={f.key} label={f.key.startsWith('map.') ? classVi(f.key.slice(4)) : f.label} htmlFor={id} hint={f.kind !== 'select' ? `${f.min} – ${f.max}` : undefined}>
                    {f.kind === 'select' ? (
                      <select id={id} className={cx(inputCls, val !== cur && 'border-moss')} value={val} onChange={(e) => set(e.target.value)}>
                        {f.options!.map((o) => <option key={String(o)} value={String(o)}>{f.labels?.[String(o)] ?? String(o)}</option>)}
                      </select>
                    ) : (
                      <input
                        id={id}
                        type="number"
                        inputMode="decimal"
                        min={f.min}
                        max={f.max}
                        step={f.step}
                        className={cx(inputCls, val !== cur && 'border-moss')}
                        value={val}
                        onChange={(e) => set(e.target.value)}
                        required
                      />
                    )}
                  </Field>
                )
              })}
            </div>
          </fieldset>
        ))}
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <Button type="submit" variant="primary" icon={Save} disabled={!changed.length || !q.data.online} loading={save.isPending || !!sentId}>
          Lưu {changed.length ? `(${changed.length})` : ''}
        </Button>
        {!!changed.length && <Button type="button" variant="ghost" onClick={() => setDraft({})}>Bỏ thay đổi</Button>}
        {sentId && <span className="text-sm text-muted">Đang chờ máy áp dụng…</span>}
      </div>
      <Confirm open={ask} title="Lưu thông số?" confirmLabel="Lưu" onConfirm={() => save.mutate()} onClose={() => setAsk(false)}>
        {confirmText}
        <ul className="mt-2 list-inside list-disc">{changed.map(([k, v]) => <li key={k}>{fields.find((f) => f.key === k)?.label}: {String(q.data?.values?.[k])} → {v}</li>)}</ul>
      </Confirm>
    </form>
  )
}
