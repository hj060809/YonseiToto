import type { Metadata } from 'next'
import { Footer } from '@/components/Footer'
import { Navbar } from '@/components/Navbar'
import { StepProgress } from '@/components/StepProgress'
import { TimetableResults } from '@/components/TimetableResults'

export const metadata: Metadata = { title: '시간표 후보 | 연픽' }

export default function ResultsPage() {
  return (
    <>
      <Navbar />

      <main className="min-h-[calc(100vh-4rem-5.5rem)] px-5 pb-24 pt-8 md:px-10 md:pt-10">
        <div className="mx-auto w-full max-w-[1120px]">
          <StepProgress current={5} />
          <h1 className="mt-8 text-[28px] font-bold tracking-[-0.02em] text-ink">시간표 후보</h1>
          <p className="mt-2 max-w-[640px] text-[15px] leading-[1.7] text-muted">
            옆으로 넘기며 비교하고, 마음에 드는 안을 골라 직접 고쳐요. 남는 학점은 연픽이 전공과 교양으로 채웠어요.
          </p>

          <TimetableResults />
        </div>
      </main>

      <Footer />
    </>
  )
}
