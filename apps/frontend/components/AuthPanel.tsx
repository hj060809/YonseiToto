'use client'

import { useQuery } from '@apollo/client/react'
import { useRouter, useSearchParams } from 'next/navigation'
import { useEffect, useState } from 'react'
import { LoginForm } from '@/components/LoginForm'
import { SignupForm } from '@/components/SignupForm'
import { ME } from '@/graphql/client/auth/queries'
import { safeNext } from '@/libs/routes'

type Mode = 'login' | 'signup'

const COPY: Record<Mode, { tab: string; title: string; body: string }> = {
  login: {
    tab: '로그인',
    title: '로그인',
    body: '가입한 연세 이메일로 로그인해요.',
  },
  signup: {
    tab: '처음이에요',
    title: '가입',
    body: '연세 이메일과 내 정보를 적으면 바로 가입돼요. 마일리지 총량은 소속으로 계산해요.',
  },
}

export function AuthPanel() {
  // /login?mode=signup 으로 들어오면 가입 탭부터 연다
  const params = useSearchParams()
  const initial: Mode = params.get('mode') === 'signup' ? 'signup' : 'login'
  // 로그인이나 가입을 마치면 갈 곳 (예: 시간표 만들기 버튼에서 왔으면 이번 학기 정보)
  const next = safeNext(params.get('next'))
  const [mode, setMode] = useState<Mode>(initial)

  // 이미 로그인했으면 이 화면에 머물 필요가 없다
  const router = useRouter()
  const { data } = useQuery(ME)
  const loggedIn = Boolean(data?.me)
  useEffect(() => {
    if (loggedIn) router.replace(next)
  }, [loggedIn, router, next])

  return (
    <div>
      <div role="tablist" aria-label="로그인 또는 가입" className="flex gap-6 border-b border-line">
        {(['login', 'signup'] as const).map((m) => {
          const selected = mode === m
          return (
            <button
              key={m}
              type="button"
              role="tab"
              id={`auth-tab-${m}`}
              aria-selected={selected}
              aria-controls="auth-panel"
              onClick={() => setMode(m)}
              className={`-mb-px border-b-2 pb-3 text-[16px] transition-colors ${
                selected
                  ? 'border-navy font-semibold text-ink'
                  : 'border-transparent text-muted hover:text-ink'
              }`}
            >
              {COPY[m].tab}
            </button>
          )
        })}
      </div>

      <div id="auth-panel" role="tabpanel" aria-labelledby={`auth-tab-${mode}`} className="pt-8">
        <h1 className="text-[32px] font-bold tracking-[-0.02em] text-ink">{COPY[mode].title}</h1>
        <p className="mt-3 text-[16px] leading-[1.7] text-muted">{COPY[mode].body}</p>
        {mode === 'login' ? <LoginForm next={next} /> : <SignupForm next={next} />}
      </div>
    </div>
  )
}
