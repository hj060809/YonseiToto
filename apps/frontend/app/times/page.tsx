import type { Metadata } from 'next'
import { Footer } from '@/components/Footer'
import { Navbar } from '@/components/Navbar'
import { StepProgress } from '@/components/StepProgress'
import { TimePlanForm } from '@/components/TimePlanForm'

export const metadata: Metadata = { title: '시간 고르기 | 연픽' }

export default function TimesPage() {
  return (
    <>
      <Navbar />

      <main className="min-h-[calc(100vh-4rem-5.5rem)] px-5 pb-24 pt-14 md:px-10 md:pt-20">
        <div className="mx-auto w-full max-w-[1120px]">
          <StepProgress current={3} />
          <h1 className="mt-10 text-[32px] font-bold tracking-[-0.02em] text-ink">시간 고르기</h1>
          <p className="mt-3 max-w-[640px] text-[16px] leading-[1.7] text-muted">
            수업이 안 되는 시간과 비우고 싶은 요일을 알려 주세요. 이 조건에 맞는 시간표만 골라요.
          </p>

          <TimePlanForm />
        </div>
      </main>

      <Footer />
    </>
  )
}
