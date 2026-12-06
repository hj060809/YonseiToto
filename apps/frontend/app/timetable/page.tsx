import type { Metadata } from 'next'
import { Footer } from '@/components/Footer'
import { Navbar } from '@/components/Navbar'
import { StepProgress } from '@/components/StepProgress'
import { TimetableEditor } from '@/components/TimetableEditor'
import { parseId } from '@/libs/routes'

export const metadata: Metadata = { title: '시간표 고치기 | 연픽' }

export default async function TimetableEditPage({
  searchParams,
}: {
  searchParams: Promise<{ id?: string | string[]; new?: string | string[] }>
}) {
  const params = await searchParams
  return (
    <>
      <Navbar />

      <main className="min-h-[calc(100vh-4rem-5.5rem)] px-5 pb-24 pt-8 md:px-10 md:pt-10">
        <div className="mx-auto w-full max-w-[1120px]">
          <StepProgress current={5} />
          <h1 className="mt-8 text-[28px] font-bold tracking-[-0.02em] text-ink">시간표 고치기</h1>
          <p className="mt-2 max-w-[640px] text-[15px] leading-[1.7] text-muted">
            분반을 바꾸고, 빼고, 더해서 원하는 시간표를 완성해요.
          </p>

          <TimetableEditor id={parseId(params.id)} fresh={params.new === '1'} />
        </div>
      </main>

      <Footer />
    </>
  )
}
