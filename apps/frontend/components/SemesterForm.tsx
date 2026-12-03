'use client'

import { useMutation, useQuery } from '@apollo/client/react'
import { useRouter } from 'next/navigation'
import { useEffect, useId, useState } from 'react'
import type { CurrentSemesterQuery } from '@/__generated__/graphql'
import { GradeRadio } from '@/components/GradeRadio'
import { ME } from '@/graphql/client/auth/queries'
import { SAVE_SEMESTER_STATUS } from '@/graphql/client/semester/mutations'
import { CURRENT_SEMESTER } from '@/graphql/client/semester/queries'
import { errorMessage } from '@/libs/graphqlError'
import { COURSES_HREF, LOGIN_HREF, SEMESTER_HREF } from '@/libs/routes'

// 직전 학기 최대 수강 학점 고르기. 편람 기준은 18, 19, 24학점이고 성적 우수면 3학점을 더한다
const ALLOWED_CREDITS = Array.from({ length: 27 - 9 + 1 }, (_, i) => 27 - i)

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

  // 처음 불러올 때만 기다린다. 저장 뒤 다시 불러올 때는 폼을 그대로 둔다 (입력과 완료 문구 유지)
  if (loggedOut || !info) {
    if (current.error) {
      return <p className="mt-8 text-[14px] text-[#c2410c]">{errorMessage(current.error)}</p>
    }
    return <p className="mt-8 text-[14px] text-muted">불러오는 중이에요.</p>
  }

  // 저장한 값이 있으면 그 값으로, 없으면 내 정보의 학년만 채운다. key 로 학기가 바뀌면 새로 그린다
  return <Fields key={`${info.year}-${info.term}`} info={info} />
}

type Info = CurrentSemesterQuery['currentSemester']

function Fields({ info }: { info: Info }) {
  const router = useRouter()
  const saved = info.status
  const [grade, setGrade] = useState<number | null>(saved?.grade ?? info.profileGrade ?? null)
  const [isGraduate, setIsGraduate] = useState<boolean | null>(saved?.isGraduate ?? null)
  const [earned, setEarned] = useState(toText(saved?.earnedCredits))
  const [prevEarned, setPrevEarned] = useState(toText(saved?.prevEarnedCredits))
  const [prevAllowed, setPrevAllowed] = useState(toText(saved?.prevAllowedCredits))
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
        if (!grade || prevTooMany || loading) return
        touch()
        save({
          variables: {
            input: {
              grade,
              isGraduate,
              earnedCredits: earnedN,
              prevEarnedCredits: prevEarnedN,
              prevAllowedCredits: prevAllowedN,
            },
          },
        })
          .then(() => router.push(COURSES_HREF))
          .catch((error) => setServerError(errorMessage(error)))
      }}
    >
      <p className="-mb-2 text-[15px] font-semibold text-ink">
        {info.year}학년도 {info.term}학기 수강신청 기준
      </p>

      <div className="grid grid-cols-1 gap-8 md:grid-cols-2 md:gap-10">
        <GradeRadio
          value={grade}
          onChange={(g) => {
            setGrade(g)
            touch()
          }}
        />
        <GraduateRadio
          value={isGraduate}
          onChange={(v) => {
            setIsGraduate(v)
            touch()
          }}
        />
      </div>

      <div className="grid grid-cols-1 gap-8 border-t border-line pt-8 md:grid-cols-3 md:gap-10">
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
        <strong className="font-bold text-navy">모르는 칸은 비워도 돼요.</strong> 비운 칸은 지난
        신청자들의 중간값으로 계산해요.
      </p>

      <div className="flex flex-col gap-3 border-t border-line pt-8 sm:flex-row sm:items-center">
        <button
          type="submit"
          disabled={!grade || prevTooMany || loading}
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

function GraduateRadio({
  value,
  onChange,
}: {
  value: boolean | null
  onChange: (value: boolean | null) => void
}) {
  const labelId = useId()
  const options: { label: string; value: boolean }[] = [
    { label: '아니요', value: false },
    { label: '예', value: true },
  ]
  return (
    <div>
      <p id={labelId} className="text-[14px] font-semibold text-ink">
        이번 학기 졸업 또는 수료 신청
      </p>
      <div role="radiogroup" aria-labelledby={labelId} className="mt-2 flex h-13 gap-1.5">
        {options.map((o) => {
          const checked = value === o.value
          return (
            <button
              key={o.label}
              type="button"
              role="radio"
              aria-checked={checked}
              // 고른 것을 한 번 더 누르면 비운다
              onClick={() => onChange(checked ? null : o.value)}
              className={`flex-1 rounded-[10px] border text-[16px] transition-colors ${
                checked
                  ? 'border-navy bg-navy font-semibold text-white'
                  : 'border-[#d9dfe8] bg-white text-ink hover:border-navy'
              }`}
            >
              {o.label}
            </button>
          )
        })}
      </div>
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
