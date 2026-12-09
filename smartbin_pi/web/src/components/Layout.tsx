import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { BarChart3, History, Home, Leaf, Lock, Settings, Trash2, WifiOff } from 'lucide-react'
import { useDevice } from '../lib/device'
import { cx } from './ui'
import { binAccent } from './trash'
import { ThemeToggle } from './theme-toggle'
import type { BinInfo } from '../lib/api'

export function Layout() {
  const { overview, error, loading } = useDevice()
  const monitored = overview?.bins?.find((b) => b.monitored)
  const nav = [
    { to: '/', label: 'Tổng quan', icon: Home, end: true },
    { to: monitored ? `/thung/${monitored.id}` : '/thung', label: 'Thùng', icon: Trash2 },
    { to: '/lich-su', label: 'Lịch sử', icon: History },
    { to: '/thong-ke', label: 'Thống kê', icon: BarChart3 },
    { to: '/cai-dat', label: 'Cài đặt', icon: Settings },
  ]
  const bins = overview?.bins ?? []
  const { pathname } = useLocation()
  const [binMenu, setBinMenu] = useState(false) // list con thùng trên điện thoại
  useEffect(() => setBinMenu(false), [pathname])
  const offline = !loading && (error || (overview?.device && !overview.online))

  return (
    <div className="lg:grid lg:grid-cols-[15rem_1fr]">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-surface focus:p-3">
        Bỏ qua tới nội dung
      </a>

      {/* máy tính: thanh bên */}
      <aside className="sticky top-0 hidden h-dvh flex-col border-r border-line px-4 py-6 lg:flex">
        <Brand />
        <nav aria-label="Chính" className="mt-8 flex flex-col gap-1">
          {nav.map((n) => (
            <div key={n.label}>
              <NavLink
                to={n.to}
                end={n.end}
                className={({ isActive }) =>
                  cx(
                    'flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-medium transition-colors duration-150',
                    isActive ? 'bg-moss-soft text-moss' : 'text-muted hover:bg-sunken hover:text-ink',
                  )
                }
              >
                <n.icon aria-hidden size={18} />
                {n.label}
              </NavLink>
              {n.icon === Trash2 && <BinList bins={bins} className="ml-5 mt-1 border-l border-line pl-2" />}
            </div>
          ))}
        </nav>
        <div className="mt-auto">
          <DeviceStatus />
        </div>
      </aside>

      <div className="min-w-0">
        {/* điện thoại: thanh trên */}
        <div className="flex items-center justify-between border-b border-line px-4 py-3 lg:hidden">
          <Brand />
          <div className="flex items-center gap-3">
            <DeviceStatus compact />
            <ThemeToggle />
          </div>
        </div>

        {offline && (
          <div role="alert" className="flex items-center gap-2 border-b border-warn/30 bg-warn-soft px-4 py-2.5 text-sm text-warn sm:px-8">
            <WifiOff aria-hidden size={16} className="shrink-0" />
            {error
              ? 'Không kết nối được máy chủ web. Số liệu đang hiện có thể đã cũ.'
              : `Thùng rác mất kết nối${overview?.last_seen ? ` từ ${overview.last_seen}` : ''}. Số liệu bên dưới là lần cập nhật cuối.`}
          </div>
        )}

        {/* máy tính: góc phải trên, có hàng riêng để không đè lên tiêu đề trang */}
        <div className="mx-auto hidden max-w-6xl justify-end px-8 pt-4 lg:flex">
          <ThemeToggle />
        </div>

        <main id="main" className="mx-auto max-w-6xl px-4 pb-28 pt-6 sm:px-8 sm:pt-10 lg:pb-12 lg:pt-2">
          <Outlet />
        </main>
      </div>

      {/* điện thoại: thanh dưới */}
      <nav aria-label="Chính" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-line bg-surface/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden">
        {binMenu && (
          <BinList bins={bins} className="absolute inset-x-2 bottom-full mb-2 rounded-2xl border border-line bg-surface p-2 shadow-lg" />
        )}
        {nav.map((n) => (
          <NavLink
            onClick={(e) => {
              if (n.icon !== Trash2 || !bins.length) return setBinMenu(false)
              e.preventDefault()
              setBinMenu((v) => !v)
            }}
            aria-expanded={n.icon === Trash2 ? binMenu : undefined}
            key={n.label}
            to={n.to}
            end={n.end}
            className={({ isActive }) =>
              cx('flex min-h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium', isActive ? 'text-moss' : 'text-muted')
            }
          >
            <n.icon aria-hidden size={20} />
            {n.label}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}

/** List con của mục "Thùng": thùng chưa lắp cảm biến bị khóa. */
function BinList({ bins, className }: { bins: BinInfo[]; className: string }) {
  const row = 'flex min-h-11 items-center gap-2 rounded-xl px-3 text-sm'
  if (!bins.length) return null
  return (
    <ul className={className}>
      {bins.map((b) => (
        <li key={b.id}>
          {b.monitored ? (
            <NavLink
              to={`/thung/${b.id}`}
              className={({ isActive }) => cx(row, 'transition-colors duration-150', isActive ? 'bg-moss-soft font-medium text-moss' : 'text-ink hover:bg-sunken')}
            >
              <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ background: binAccent(b.id) }} />
              <span className="truncate">{b.name}</span>
            </NavLink>
          ) : (
            <span aria-disabled="true" title="Chưa lắp cảm biến" className={cx(row, 'cursor-not-allowed text-muted opacity-60')}>
              <Lock aria-hidden size={12} className="shrink-0" />
              <span className="truncate">{b.name}</span>
              <span className="sr-only">(chưa lắp cảm biến)</span>
            </span>
          )}
        </li>
      ))}
    </ul>
  )
}

function Brand() {
  return (
    <div className="flex items-center gap-2.5">
      <span className="grid size-9 place-items-center rounded-xl bg-moss text-moss-ink">
        <Leaf aria-hidden size={18} />
      </span>
      <span className="font-serif text-xl font-semibold tracking-tight">SmartBin</span>
    </div>
  )
}

function DeviceStatus({ compact }: { compact?: boolean }) {
  const { overview, loading } = useDevice()
  if (loading) return null
  if (!overview?.device) return <span className="text-xs text-muted">Chưa có thiết bị</span>
  const on = overview.online
  return (
    <div className={cx('flex items-center gap-2 text-xs', !compact && 'rounded-xl bg-sunken p-3')}>
      <span aria-hidden className={cx('size-2 rounded-full', on ? 'bg-moss' : 'bg-warn')} />
      <span>
        <span className="font-medium">{on ? 'Đang hoạt động' : 'Mất kết nối'}</span>
        {!compact && <span className="block text-muted">{overview.device}</span>}
      </span>
    </div>
  )
}
