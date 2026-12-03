'use client'

import { useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { ME } from '@/graphql/client/auth/queries'
import { LOGIN_HREF, SEMESTER_HREF } from '@/libs/routes'

/** 시간표 만들기 버튼. 로그인했으면 이번 학기 정보로, 아니면 로그인한 뒤 그리로 가게 한다. */
export function StartLink({ className, children }: { className?: string; children: React.ReactNode }) {
  const { data } = useQuery(ME)
  const href = data?.me
    ? SEMESTER_HREF
    : `${LOGIN_HREF}?next=${encodeURIComponent(SEMESTER_HREF)}`
  return (
    <Link href={href} className={className}>
      {children}
    </Link>
  )
}
