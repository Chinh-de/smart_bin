// Gọi API của server/app.py. Mọi đường dẫn tương đối: chạy dev qua proxy của Vite, chạy thật do Flask phục vụ.

export type Weight = {
  grams: number | null
  live_grams: number | null
  stable: boolean
  calibrated: boolean
  error: string | null
  raw?: number
  offset?: number
  scale?: number
  msg?: { ok: boolean; text: string; ts: number } | null
}

export type Fill = {
  bin_id: number
  pct: number | null
  level: 'ok' | 'warn' | 'full' | null
  distance_cm: number | null
  live_cm?: number | null
  empty_cm: number
  full_cm: number
  warn_pct: number
  full_pct: number
  fresh: boolean
}

export type BinInfo = {
  id: number
  name: string
  classes: string[]
  today: number
  since_empty: number
  last_empty: string | null
  monitored: boolean
}

export type SmartEvent = {
  event_id: string
  device_id: string
  ts: string
  result: 'BIN' | 'REJECT' | 'ERROR'
  bin_id: number | null
  bin_name: string | null
  message: string | null
  top_class: string | null
  top_prob: number | null
  top3: [string, number][] | null
  bin_probs: Record<string, number> | null
  uncertain: boolean
  distance_cm: number | null
  inference_ms: number | null
  total_ms: number | null
  model: string | null
  image_path: string | null
  weight_g: number | null
  corrected_class: string | null
  corrected_at: string | null
}

export type FirmwareVersion = {
  sha?: string
  branch?: string
  date?: string
  subject?: string
  branches?: string[]
  dirty?: boolean
  latest?: string | null
  error?: string
}

export type Overview = {
  device: string | null
  devices: string[]
  online?: boolean
  last_seen?: string | null
  firmware?: FirmwareVersion | null
  live?: boolean
  weight?: Weight | null
  distance?: { cm: number; trigger_cm?: number; clear_cm?: number } | null
  fill?: Fill | null
  scale_bin?: number | null
  bins?: BinInfo[]
  today?: { total: number; ok: number; error: number }
  latest?: SmartEvent | null
}

export type Stats = {
  total: number
  wrong: number
  reject: number
  error: number
  uncertain: number
  avg_inference_ms: number
  avg_total_ms: number
  by_bin: { k: string; n: number }[]
  bin_classes?: { bin_id: number; k: string; n: number }[]
  bin_empties?: { bin_id: number; n: number; grams: number | null }[]
  by_class: { k: string; n: number }[]
  by_hour: { k: string; n: number }[]
  by_day: { k: string; n: number }[]
}

export type ConfigField = {
  group: string
  key: string
  label: string
  kind: 'int' | 'number' | 'select' | 'text'
  min?: number
  max?: number
  step?: number
  options?: (string | number)[]
  labels?: Record<string, string>
}

export type DeviceConfig = {
  online: boolean
  fields: ConfigField[] | null
  values?: Record<string, string | number>
  pending?: { id: string } | null
  result?: { id: string; ok: boolean; error?: string; changes?: string[]; ts: number } | null
}

export type FirmwareStep = { step: string; ok: boolean | null; text: string; ts: number }
export type FirmwareInfo = {
  version: FirmwareVersion | null
  online: boolean
  job: { ref: string | null; state: 'queued' | 'running' | 'ok' | 'failed'; steps: FirmwareStep[]; ts: number } | null
  history: { ts: string; ref: string | null; status: string; log: FirmwareStep[] }[]
}

export type Empty = {
  id: number
  ts: string
  weight_g: number | null
  items: number
  fill_pct: number | null
  by: 'user' | 'auto'
}

export class ApiError extends Error {}

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init)
  let body: unknown = null
  try {
    body = await r.json()
  } catch {
    /* không phải JSON */
  }
  if (!r.ok) {
    const msg = (body as { error?: string } | null)?.error
    throw new ApiError(msg ?? `Lỗi máy chủ (HTTP ${r.status})`)
  }
  return body as T
}

const post = <T,>(url: string, data?: unknown) =>
  req<T>(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data ?? {}),
  })

const q = (params: Record<string, string | number | null | undefined>) => {
  const s = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== null && v !== undefined && v !== '') s.set(k, String(v))
  const str = s.toString()
  return str ? `?${str}` : ''
}

export const api = {
  overview: (device?: string | null) => req<Overview>(`/api/overview${q({ device })}`),
  events: (f: { device?: string | null; bin?: number | null; class?: string; result?: string; date?: string; limit?: number }) =>
    req<SmartEvent[]>(`/api/events${q(f)}`),
  event: (id: string) => req<SmartEvent>(`/api/events/${id}`),
  correct: (id: string, cls: string | null) => post(`/api/events/${id}/correct`, { class: cls }),
  classes: () => req<string[]>('/api/classes'),
  stats: (date?: string) => req<Stats>(`/api/stats${q({ date })}`),
  fillHistory: (device: string, bin: number, hours: number) =>
    req<{ ts: string; pct: number; distance_cm: number }[]>(`/api/fill/history${q({ device, bin, hours })}`),
  weightSeries: (device: string, hours: number, bucket: 'hour' | 'day') =>
    req<{ samples: { ts: string; grams: number }[]; per_bucket: { k: string; bin_id: number; n: number }[] }>(
      `/api/weights/series${q({ device, hours, bucket })}`,
    ),
  empties: (device: string, bin: number) => req<Empty[]>(`/api/bins/${device}/${bin}/empties`),
  markEmpty: (device: string, bin: number) => post(`/api/bins/${device}/${bin}/empty`),
  config: (device: string) => req<DeviceConfig>(`/api/config/${device}`),
  setConfig: (device: string, values: Record<string, string | number>) =>
    post<{ id: string }>(`/api/config/${device}`, { values }),
  command: (device: string, cmd: Record<string, unknown>) => post(`/api/command/${device}`, cmd),
  firmware: (device: string) => req<FirmwareInfo>(`/api/firmware/${device}`),
}
