import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { Overview } from './pages/Overview'
import { Skeleton } from './components/ui'
import { History } from './pages/History'
import { EventDetail } from './pages/EventDetail'
// trang có biểu đồ (recharts nặng): tải khi mở
const BinIndex = lazy(() => import('./pages/BinDetail').then((m) => ({ default: m.BinIndex })))
const BinDetail = lazy(() => import('./pages/BinDetail').then((m) => ({ default: m.BinDetail })))
const Stats = lazy(() => import('./pages/Stats').then((m) => ({ default: m.Stats })))
const wait = (el: React.ReactNode) => <Suspense fallback={<Skeleton className="h-96" />}>{el}</Suspense>
import { Settings } from './pages/Settings'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Overview />} />
          <Route path="thung" element={wait(<BinIndex />)} />
          <Route path="thung/:id" element={wait(<BinDetail />)} />
          <Route path="lich-su" element={<History />} />
          <Route path="lich-su/:id" element={<EventDetail />} />
          <Route path="thong-ke" element={wait(<Stats />)} />
          <Route path="cai-dat" element={<Settings />} />
          <Route path="cai-dat/:tab" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
