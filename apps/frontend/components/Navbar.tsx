import Image from 'next/image'
import Link from 'next/link'
import { LOGIN_HREF, START_HREF } from '@/libs/routes'

const NAV_ITEMS = [
  { label: '사용 순서', href: '/#how' },
  { label: '평가 기준', href: '/#criteria' },
  { label: '마일리지 배분', href: '/#mileage' },
  { label: '이용 안내', href: '/#principles' },
]

function SearchIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none" stroke="currentColor" strokeWidth="1.8">
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-3.5-3.5" strokeLinecap="round" />
    </svg>
  )
}

function UserIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none" stroke="currentColor" strokeWidth="1.8">
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" strokeLinecap="round" />
    </svg>
  )
}

export function Navbar() {
  return (
    <header className="sticky top-0 z-10 border-b border-line bg-white/95 backdrop-blur-sm">
      <div className="flex h-16 items-center justify-between px-5 md:px-10">
        <div className="flex items-center gap-12">
          <Link href="/" className="flex items-center gap-2">
            <Image src="/logo.svg" alt="" width={28} height={28} priority />
            <span className="text-[19px] font-bold tracking-tight text-navy">연픽</span>
          </Link>

          <nav className="hidden items-center gap-9 md:flex">
            {NAV_ITEMS.map((item) => (
              <Link
                key={item.label}
                href={item.href}
                className="text-[15px] font-medium text-ink transition-colors hover:text-navy"
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            aria-label="과목 검색"
            className="flex h-10 w-10 items-center justify-center rounded-full text-ink transition-colors hover:bg-sky"
          >
            <SearchIcon />
          </button>
          <Link
            href={LOGIN_HREF}
            aria-label="로그인"
            className="flex h-10 w-10 items-center justify-center rounded-full text-ink transition-colors hover:bg-sky"
          >
            <UserIcon />
          </Link>
          <Link
            href={START_HREF}
            className="ml-2 hidden rounded-full bg-navy px-5 py-2 text-[14px] font-semibold text-white transition-colors hover:bg-[#002a5a] sm:block"
          >
            시간표 만들기
          </Link>
        </div>
      </div>
    </header>
  )
}
