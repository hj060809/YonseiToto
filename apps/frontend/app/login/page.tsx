import type { Metadata } from 'next'
import { Suspense } from 'react'
import { AuthPanel } from '@/components/AuthPanel'
import { Footer } from '@/components/Footer'
import { Navbar } from '@/components/Navbar'

export const metadata: Metadata = { title: '로그인 | 연픽' }

export default function LoginPage() {
  return (
    <>
      <Navbar />

      <main className="flex min-h-[calc(100vh-4rem-5.5rem)] items-start justify-center px-5 pb-20 pt-14 md:pt-20">
        <div className="w-full max-w-[440px]">
          {/* AuthPanel 이 주소의 ?mode= 를 읽으므로 Suspense 로 감싼다 */}
          <Suspense>
            <AuthPanel />
          </Suspense>

          <p className="mt-10 border-t border-line pt-6 text-[13px] leading-[1.7] text-muted">
            연세포탈 비밀번호는 받지 않아요. 로그인하면 이용약관과 개인정보 처리방침에 동의한 것으로
            봐요.
          </p>
        </div>
      </main>

      <Footer />
    </>
  )
}
