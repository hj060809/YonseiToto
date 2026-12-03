import type { Metadata } from 'next'
import { Footer } from '@/components/Footer'
import { Navbar } from '@/components/Navbar'
import { PriorityForm } from '@/components/PriorityForm'
import { StepProgress } from '@/components/StepProgress'

export const metadata: Metadata = { title: '우선순위 | 연픽' }

export default function PrioritiesPage() {
  return (
    <>
      <Navbar />

      <main className="min-h-[calc(100vh-4rem-5.5rem)] px-5 pb-24 pt-14 md:px-10 md:pt-20">
        <div className="mx-auto w-full max-w-[1120px]">
          <StepProgress current={4} />
          <h1 className="mt-10 text-[32px] font-bold tracking-[-0.02em] text-ink">우선순위</h1>
          <p className="mt-3 max-w-[640px] text-[16px] leading-[1.7] text-muted">
            조건을 다 맞추는 시간표가 없을 때 무엇을 먼저 지킬지 정해요.
          </p>

          <PriorityForm />
        </div>
      </main>

      <Footer />
    </>
  )
}
