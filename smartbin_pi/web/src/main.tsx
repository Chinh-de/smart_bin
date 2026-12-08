import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import './index.css'
import App from './App'
import { DeviceProvider } from './lib/device'
import { ToastProvider } from './components/toast'
import { applyTheme } from './lib/theme'

applyTheme()
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => applyTheme())

const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 500 } } })

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <DeviceProvider>
          <App />
        </DeviceProvider>
      </ToastProvider>
    </QueryClientProvider>
  </StrictMode>,
)
