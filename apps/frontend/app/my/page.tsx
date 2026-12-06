import type { Metadata } from 'next'
import { Footer } from '@/components/Footer'
import { MyPage } from '@/components/MyPage'
import { Navbar } from '@/components/Navbar'

export const metadata: Metadata = { title: '마이 페이지 | 연픽' }

export default function MyPageRoute() {
  return (
    <>
      <Navbar />

      <main className="min-h-[calc(100vh-4rem-5.5rem)] px-5 pb-24 pt-8 md:px-10 md:pt-10">
        <div className="mx-auto w-full max-w-[1120px]">
          <h1 className="text-[28px] font-bold tracking-[-0.02em] text-ink">마이 페이지</h1>
          <MyPage />
        </div>
      </main>

      <Footer />
    </>
  )
}
