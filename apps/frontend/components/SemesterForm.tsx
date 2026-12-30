'use client'

import { useMutation, useQuery } from '@apollo/client/react'
import { useRouter } from 'next/navigation'
import { useEffect, useId, useState } from 'react'
import Link from 'next/link'
import type { CurrentSemesterQuery, MeQuery } from '@/__generated__/graphql'
import { ME } from '@/graphql/client/auth/queries'
import { SAVE_SEMESTER_STATUS } from '@/graphql/client/semester/mutations'
import { CURRENT_SEMESTER } from '@/graphql/client/semester/queries'
import { errorMessage } from '@/libs/graphqlError'
import { COURSES_HREF, LOGIN_HREF, PROFILE_HREF, SEMESTER_HREF } from '@/libs/routes'

// 직전 학기 최대 수강 학점 고르기. 편람 기준은 18, 19, 24학점이고 성적 우수면 3학점을 더한다
const ALLOWED_CREDITS = Array.from({ length: 27 - 9 + 1 }, (_, i) => 27 - i)
// 이번 학기 최대 학점. 연세대 학기당 신청 상한은 계열에 따라 18·19학점, 직전 학기 평점 3.75 이상이면 3학점 더 (최대 22)
const MIN_CREDITS = 9
const MAX_CREDITS = 22

const toText = (n: number | null | undefined) => (n == null ? '' : String(n))
const toNumber = (text: string) => (text === '' ? null : Number(text))
const digits = (text: string) => text.replace(/\D/g, '').slice(0, 3)
const percent = (a: number, b: number) => `${Math.round(Math.min(a / b, 1) * 100)}%`

export function SemesterForm() {
  const router = useRouter()
  const me = useQuery(ME)
  const loggedOut = !me.loading && !me.data?.me
  useEffect(() => {
    if (loggedOut) router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(SEMESTER_HREF)}`)
  }, [loggedOut, router])

  const current = useQuery(CURRENT_SEMESTER, { skip: !me.data?.me })
  const info = current.data?.currentSemester
  const profile = me.data?.me?.profile ?? null

  // 처음 불러올 때만 기다린다. 저장 뒤 다시 불러올 때는 폼을 그대로 둔다 (입력과 완료 문구 유지)
  if (loggedOut || !info) {
    if (current.error) {
      return <p className="mt-8 text-[14px] text-[#c2410c]">{errorMessage(current.error)}</p>
    }
    return <p className="mt-8 text-[14px] text-muted">불러오는 중이에요.</p>
  }

  // 저장한 값이 있으면 그 값으로 채운다. key 로 학기가 바뀌면 새로 그린다
  return <Fields key={`${info.year}-${info.term}`} info={info} profile={profile} />
}

type Info = CurrentSemesterQuery['currentSemester']
type Profile = NonNullable<NonNullable<MeQuery['me']>['profile']>

function Fields({ info, profile }: { info: Info; profile: Profile | null }) {
  const router = useRouter()
  const saved = info.status
  const [earned, setEarned] = useState(toText(saved?.earnedCredits))
  const [prevEarned, setPrevEarned] = useState(toText(saved?.prevEarnedCredits))
  const [prevAllowed, setPrevAllowed] = useState(toText(saved?.prevAllowedCredits))
  const [maxCredits, setMaxCredits] = useState(saved?.maxCredits ?? 18)
  const [serverError, setServerError] = useState<string | null>(null)
  const [save, { loading }] = useMutation(SAVE_SEMESTER_STATUS, {
    refetchQueries: ['CurrentSemester', 'Me'],
  })

  const earnedN = toNumber(earned)
  const prevEarnedN = toNumber(prevEarned)
  const prevAllowedN = toNumber(prevAllowed)
  const prevTooMany = prevEarnedN != null && prevAllowedN != null && prevEarnedN > prevAllowedN
  const graduation = info.graduationCredits

  const touch = () => setServerError(null)

  return (
    <form
      className="mt-10 flex flex-col gap-8"
      aria-label={`${info.year}학년도 ${info.term}학기 정보`}
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        if (prevTooMany || loading) return
        touch()
        save({
          variables: {
            input: {
              earnedCredits: earnedN,
              prevEarnedCredits: prevEarnedN,
              prevAllowedCredits: prevAllowedN,
              maxCredits,
            },
          },
        })
          .then(() => router.push(COURSES_HREF))
          .catch((error) => setServerError(errorMessage(error)))
      }}
    >
      <div>
        <p className="text-[15px] font-semibold text-ink">
          {info.year}학년도 {info.term}학기 수강신청 기준
        </p>
        {/* 학년과 졸업·수료 신청은 프로필에서만 고친다 */}
        {profile && (
          <p className="mt-1.5 text-[14px] text-muted">
            학년과 졸업 신청은 프로필 값(
            {profile.grade === 5 ? '5학년 이상' : `${profile.grade}학년`}
            {profile.isGraduate != null && (profile.isGraduate ? ', 졸업·수료 신청' : ', 졸업·수료 신청 안 함')}
            )으로 계산해요.{' '}
            <Link href={PROFILE_HREF} className="font-semibold text-navy underline-offset-2 hover:underline">
              프로필에서 바꾸기
            </Link>
          </p>
        )}
      </div>

      {/* 왼쪽 위부터: 이번 학기 최대 학점 · 지금까지 딴 학점 / 직전 학기에 딴 학점 · 직전 학기 최대 수강 학점 */}
      <div className="grid max-w-[820px] grid-cols-1 gap-8 md:grid-cols-2 md:gap-x-10">
        <MaxCredits
          value={maxCredits}
          onChange={(v) => {
            setMaxCredits(v)
            touch()
          }}
        />
        <CreditInput
          label="지금까지 딴 학점"
          value={earned}
          onChange={(v) => {
            setEarned(digits(v))
            touch()
          }}
          note={
            graduation == null
              ? info.graduationReason
              : earnedN != null
                ? `졸업학점 ${graduation} 중 ${percent(earnedN, graduation)}`
                : `졸업학점 ${graduation} 기준으로 비율을 계산해요.`
          }
        />
        <CreditInput
          label="직전 학기에 딴 학점"
          value={prevEarned}
          onChange={(v) => {
            setPrevEarned(digits(v))
            touch()
          }}
          error={prevTooMany ? '최대 수강 학점보다 많아요.' : undefined}
          note={
            prevEarnedN != null && prevAllowedN && !prevTooMany
              ? `최대 수강 학점의 ${percent(prevEarnedN, prevAllowedN)}`
              : '성적표의 직전 학기 취득 학점이에요.'
          }
        />
        <AllowedSelect
          value={prevAllowed}
          onChange={(v) => {
            setPrevAllowed(v)
            touch()
          }}
        />
      </div>

      <p className="text-[15px] leading-[1.7] text-muted">
        <strong className="font-bold text-navy">딴 학점은 모르면 비워도 돼요.</strong> 비운 칸은
        지난 신청자들의 중간값으로 계산해요.
      </p>

      <div className="flex flex-col gap-3 border-t border-line pt-8 sm:flex-row sm:items-center">
        <button
          type="submit"
          disabled={prevTooMany || loading}
          className="h-13 w-full rounded-full bg-navy px-10 text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd] sm:w-auto"
        >
          {loading ? '저장하는 중' : '다음'}
        </button>
        {serverError && (
          <p role="alert" className="text-[14px] text-[#c2410c]">
            {serverError}
          </p>
        )}
      </div>
    </form>
  )
}

/** 이번 학기 최대 학점: 다른 학점 칸과 같은 모양의 − 값 + 칸 */
function MaxCredits({ value, onChange }: { value: number; onChange: (value: number) => void }) {
  const id = useId()
  const noteId = useId()
  const step = 'h-full w-13 shrink-0 text-[20px] text-navy transition-colors hover:bg-[#f2f6fb] disabled:text-[#c5cfdd] disabled:hover:bg-transparent'
  return (
    <div>
      <p id={id} className="text-[14px] font-semibold text-ink">
        이번 학기 최대 학점
      </p>
      <div
        role="group"
        aria-labelledby={id}
        aria-describedby={noteId}
        className="mt-2 flex h-13 items-center overflow-hidden rounded-[10px] border border-[#d9dfe8] bg-white"
      >
        <button
          type="button"
          disabled={value <= MIN_CREDITS}
          onClick={() => onChange(value - 1)}
          aria-label="최대 학점 1학점 줄이기"
          className={`${step} border-r border-[#e5e9f0]`}
        >
          −
        </button>
        <span className="flex-1 text-center text-[16px] text-ink tabular-nums" aria-live="polite">
          {value}
          <span className="ml-1 text-[15px] text-muted">학점</span>
        </span>
        <button
          type="button"
          disabled={value >= MAX_CREDITS}
          onClick={() => onChange(value + 1)}
          aria-label="최대 학점 1학점 늘리기"
          className={`${step} border-l border-[#e5e9f0]`}
        >
          +
        </button>
      </div>
      <p id={noteId} className="mt-2 text-[13px] text-muted">
        보통 18·19학점이에요. 직전 학기 평점이 3.75 이상이면 3학점을 더 들을 수 있어요 (1학년 제외).
      </p>
    </div>
  )
}

function CreditInput({
  label,
  value,
  onChange,
  note,
  error,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  note: string
  error?: string
}) {
  const id = useId()
  const noteId = useId()
  return (
    <div>
      <label htmlFor={id} className="block text-[14px] font-semibold text-ink">
        {label}
      </label>
      <div
        className={`mt-2 flex h-13 items-center rounded-[10px] border bg-white transition-colors focus-within:border-navy ${
          error ? 'border-[#c2410c]' : 'border-[#d9dfe8]'
        }`}
      >
        <input
          id={id}
          type="text"
          inputMode="numeric"
          placeholder="비워도 돼요"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          aria-invalid={Boolean(error)}
          aria-describedby={noteId}
          className="h-full min-w-0 flex-1 rounded-l-[10px] bg-transparent px-4 text-[16px] text-ink tabular-nums outline-none placeholder:text-[#a0a8b6]"
        />
        <span className="pr-4 text-[15px] text-muted">학점</span>
      </div>
      <p id={noteId} className={`mt-2 text-[13px] ${error ? 'text-[#c2410c]' : 'text-muted'}`}>
        {error ?? note}
      </p>
    </div>
  )
}

function AllowedSelect({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const id = useId()
  const noteId = useId()
  return (
    <div>
      <label htmlFor={id} className="block text-[14px] font-semibold text-ink">
        직전 학기 최대 수강 학점
      </label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-describedby={noteId}
        className={`mt-2 h-13 w-full rounded-[10px] border border-[#d9dfe8] bg-white px-4 text-[16px] outline-none transition-colors focus:border-navy ${
          value ? 'text-ink' : 'text-[#a0a8b6]'
        }`}
      >
        <option value="">비워도 돼요</option>
        {ALLOWED_CREDITS.map((c) => (
          <option key={c} value={c} className="text-ink">
            {c}학점
          </option>
        ))}
      </select>
      <p id={noteId} className="mt-2 text-[13px] text-muted">
        편람 기준은 18, 19, 24학점이에요. 성적 우수로 3학점을 더 받았다면 더한 값을 골라요.
      </p>
    </div>
  )
}
