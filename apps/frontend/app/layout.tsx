import type { Metadata } from 'next'
import { ClientApolloProvider } from '@/components/ApolloProvider'
import { TrialNotice } from '@/components/TrialNotice'
import './globals.css'

// 링크 미리보기(카카오톡·인스타그램 등). 이미지는 app/opengraph-image.png (marketing/video 의 og 장면)
const DESCRIPTION = '취향에 맞춘 시간표 여러 안과, 안마다 마일리지를 어떻게 나눠 걸지 함께 추천해요.'
export const metadata: Metadata = {
  metadataBase: new URL('https://yonpick.duckdns.org'),
  title: '연픽 Yonpick',
  description: DESCRIPTION,
  openGraph: {
    title: '연픽 - 연세대 마일리지 수강신청 도우미',
    description: DESCRIPTION,
    siteName: '연픽',
    locale: 'ko_KR',
    type: 'website',
  },
}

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
        {/* 임시: 시범 운영 안내 */}
        <TrialNotice />
      </body>
    </html>
  )
}
