import type { Metadata } from 'next'
import { Footer } from '@/components/Footer'
import { MileagePlanner } from '@/components/MileagePlanner'
import { Navbar } from '@/components/Navbar'
import { StepProgress } from '@/components/StepProgress'
import { parseId } from '@/libs/routes'

export const metadata: Metadata = { title: '마일리지 배분하기 | 연픽' }

export default async function MileagePage({
  searchParams,
}: {
  searchParams: Promise<{ id?: string | string[] }>
}) {
  const { id } = await searchParams
  return (
    <>
      <Navbar />

      <main className="min-h-[calc(100vh-4rem-5.5rem)] px-5 pb-16 pt-6 md:px-10">
        <div className="mx-auto w-full max-w-[1120px]">
          <StepProgress current={6} />
          <h1 className="mt-5 text-[24px] font-bold tracking-[-0.02em] text-ink">마일리지 배분하기</h1>

          <MileagePlanner id={parseId(id)} />
        </div>
      </main>

      <Footer />
    </>
  )
}
