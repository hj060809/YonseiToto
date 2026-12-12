import type { Metadata } from 'next'
import { Footer } from '@/components/Footer'
import { Navbar } from '@/components/Navbar'
import { ProfileForm } from '@/components/ProfileForm'

export const metadata: Metadata = { title: '프로필 고치기 | 연픽' }

export default function ProfilePage() {
  return (
    <>
      <Navbar />

      <main className="min-h-[calc(100vh-4rem-5.5rem)] px-5 pb-24 pt-8 md:px-10 md:pt-10">
        <div className="mx-auto w-full max-w-[640px]">
          <h1 className="text-[28px] font-bold tracking-[-0.02em] text-ink">프로필 고치기</h1>
          <p className="mt-2 text-[15px] leading-[1.6] text-muted">가입할 때 적은 정보를 고쳐요. 이메일은 바꿀 수 없어요.</p>
          <ProfileForm />
        </div>
      </main>

      <Footer />
    </>
  )
}
