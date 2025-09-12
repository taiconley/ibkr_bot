import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'IBKR Trading Platform',
  description: 'Comprehensive trading platform with strategy development, backtesting, and live trading capabilities',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
