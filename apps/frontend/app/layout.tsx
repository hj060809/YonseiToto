import type { Metadata } from 'next'
import { ClientApolloProvider } from '@/components/ApolloProvider'
import './globals.css'

export const metadata: Metadata = { title: 'Mileage' }

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body>
        <ClientApolloProvider>{children}</ClientApolloProvider>
      </body>
    </html>
  )
}
