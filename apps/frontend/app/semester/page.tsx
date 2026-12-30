import type { Metadata } from 'next'
import { Footer } from '@/components/Footer'
import { Navbar } from '@/components/Navbar'
import { StepProgress } from '@/components/StepProgress'
import { SemesterForm } from '@/components/SemesterForm'

export const metadata: Metadata = { title: '이번 학기 정보 | 연픽' }

export default function SemesterPage() {
  return (
    <>
      <Navbar />

      <main className="min-h-[calc(100vh-4rem-5.5rem)] px-5 pb-24 pt-14 md:px-10 md:pt-20">
        <div className="mx-auto w-full max-w-[1120px]">
          <StepProgress current={1} />
          <h1 className="mt-10 text-[32px] font-bold tracking-[-0.02em] text-ink">이번 학기 정보</h1>
          <p className="mt-3 max-w-[640px] text-[16px] leading-[1.7] text-muted">
            최대 학점만큼 시간표를 채워요. 같은 마일리지를 건 학생끼리는 이수 학점 비율로 순서를
            가려서, 딴 학점을 적으면 합격 가능성을 더 정확히 계산해요.
          </p>

          <SemesterForm />
        </div>
      </main>

      <Footer />
    </>
  )
}
