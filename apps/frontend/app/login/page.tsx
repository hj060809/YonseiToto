import type { Metadata } from 'next'
import { Footer } from '@/components/Footer'
import { LoginForm } from '@/components/LoginForm'
import { Navbar } from '@/components/Navbar'

export const metadata: Metadata = { title: '로그인 | 연픽' }

export default function LoginPage() {
  return (
    <>
      <Navbar />

      <main className="flex min-h-[calc(100vh-4rem-5.5rem)] items-start justify-center px-5 pb-20 pt-20 md:pt-28">
        <div className="w-full max-w-[400px]">
          <h1 className="text-[32px] font-bold tracking-[-0.02em] text-ink">로그인</h1>
          <p className="mt-3 text-[16px] leading-[1.7] text-muted">
            연세 이메일로 받은 링크를 누르면 로그인돼요. 처음이면 그대로 가입돼요.
          </p>

          <LoginForm />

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
