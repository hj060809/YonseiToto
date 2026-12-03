import Link from 'next/link'

export function Footer() {
  return (
    <footer className="px-5 md:px-10">
      <div className="mx-auto flex w-full max-w-[1200px] flex-col gap-3 py-8 text-[13px] text-muted md:flex-row md:justify-between">
        <p>연픽은 연세대학교 공식 서비스가 아니에요.</p>
        <div className="flex gap-6">
          <Link href="#" className="hover:text-ink">
            이용약관
          </Link>
          <Link href="#" className="hover:text-ink">
            개인정보 처리방침
          </Link>
          <Link href="#" className="hover:text-ink">
            문의
          </Link>
        </div>
      </div>
    </footer>
  )
}
