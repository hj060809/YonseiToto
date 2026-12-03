import type { Metadata } from 'next'
import { ClientApolloProvider } from '@/components/ApolloProvider'
import './globals.css'

export const metadata: Metadata = { title: '연픽 Yonpick' }

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <head>
        <link
          rel="stylesheet"
          href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"
        />
      </head>
      <body>
        <ClientApolloProvider>{children}</ClientApolloProvider>
      </body>
    </html>
  )
}
