import { createContext, useContext, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, type Overview } from './api'

// Thiết bị đang xem + dữ liệu tổng quan (poll mỗi giây), dùng chung cho mọi trang.
type Ctx = {
  device: string | null
  setDevice: (d: string) => void
  overview: Overview | undefined
  loading: boolean
  error: Error | null
  updatedAt: number
}

const DeviceCtx = createContext<Ctx | null>(null)

export function DeviceProvider({ children }: { children: ReactNode }) {
  const [want, setWant] = useState<string | null>(() => localStorage.getItem('device'))
  const q = useQuery({
    queryKey: ['overview', want],
    queryFn: () => api.overview(want),
    refetchInterval: 1000,
    refetchIntervalInBackground: false,
  })
  const setDevice = (d: string) => {
    localStorage.setItem('device', d)
    setWant(d)
  }
  return (
    <DeviceCtx.Provider
      value={{
        device: q.data?.device ?? null,
        setDevice,
        overview: q.data,
        loading: q.isPending,
        error: q.error,
        updatedAt: q.dataUpdatedAt,
      }}
    >
      {children}
    </DeviceCtx.Provider>
  )
}

export function useDevice() {
  const c = useContext(DeviceCtx)
  if (!c) throw new Error('useDevice ngoài DeviceProvider')
  return c
}
