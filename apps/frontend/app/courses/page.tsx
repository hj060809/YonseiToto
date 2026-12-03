import type { Metadata } from 'next'
import { CoursePlanForm } from '@/components/CoursePlanForm'
import { Footer } from '@/components/Footer'
import { Navbar } from '@/components/Navbar'
import { StepProgress } from '@/components/StepProgress'

export const metadata: Metadata = { title: '과목 고르기 | 연픽' }

export default function CoursesPage() {
  return (
    <>
      <Navbar />

      <main className="min-h-[calc(100vh-4rem-5.5rem)] px-5 pb-24 pt-14 md:px-10 md:pt-20">
        <div className="mx-auto w-full max-w-[1120px]">
          <StepProgress current={2} />
          <h1 className="mt-10 text-[32px] font-bold tracking-[-0.02em] text-ink">과목 고르기</h1>
          <p className="mt-3 max-w-[640px] text-[16px] leading-[1.7] text-muted">
            듣고 싶은 과목을 담고, 얼마나 듣고 싶은지만 골라요. 분반과 시간은 연픽이 맞춰 줘요.
          </p>

          <CoursePlanForm />
        </div>
      </main>

      <Footer />
    </>
  )
}
