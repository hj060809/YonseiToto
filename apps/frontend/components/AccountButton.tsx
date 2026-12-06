'use client'

import { useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { LOG_OUT } from '@/graphql/client/auth/mutations'
import { ME } from '@/graphql/client/auth/queries'
import { LOGIN_HREF, MY_HREF } from '@/libs/routes'

function UserIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none" stroke="currentColor" strokeWidth="1.8">
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" strokeLinecap="round" />
    </svg>
  )
}

/** 내비게이션 오른쪽 계정 자리. 로그인했으면 아이디와 로그아웃, 아니면 로그인 링크. */
export function AccountButton() {
  const { data } = useQuery(ME)
  const [logOut, { loading }] = useMutation(LOG_OUT, {
    refetchQueries: ['Me'],
    awaitRefetchQueries: true,
  })
  const me = data?.me

  if (!me) {
    return (
      <Link
        href={LOGIN_HREF}
        aria-label="로그인"
        className="flex h-10 w-10 items-center justify-center rounded-full text-ink transition-colors hover:bg-sky"
      >
        <UserIcon />
      </Link>
    )
  }

  return (
    <div className="flex items-center gap-1">
      <Link
        href={MY_HREF}
        aria-label="마이 페이지"
        title="마이 페이지"
        className="flex h-10 items-center gap-1.5 rounded-full px-2.5 text-[14px] text-muted transition-colors hover:bg-sky hover:text-ink"
      >
        <UserIcon />
        <span className="hidden md:inline">{me.email.split('@')[0]}</span>
      </Link>
      <button
        type="button"
        disabled={loading}
        onClick={() => logOut().catch(() => {})}
        className="rounded-full px-3 py-2 text-[14px] font-medium text-ink transition-colors hover:bg-sky disabled:text-muted"
      >
        로그아웃
      </button>
    </div>
  )
}
