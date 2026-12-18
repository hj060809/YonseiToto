'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useId, useState } from 'react'
import type { CoursePlanQuery } from '@/__generated__/graphql'
import { ME } from '@/graphql/client/auth/queries'
import { SAVE_COURSE_PLAN } from '@/graphql/client/plan/mutations'
import { COURSE_PLAN, SEARCH_COURSES } from '@/graphql/client/plan/queries'
import { errorMessage } from '@/libs/graphqlError'
import { COURSES_HREF, LOGIN_HREF, SEMESTER_HREF, TIMES_HREF } from '@/libs/routes'

type Plan = CoursePlanQuery['coursePlan']
type Option = Plan['suggestions'][number]
type Area = Plan['areas'][number]
type AreaPick = { area: string; count: number }
type Level = 'required' | 'wanted' | 'optional'
type Pick = { course: Option; level: Level; isRetake: boolean }

const LEVELS: { value: Level; label: string }[] = [
  { value: 'required', label: '꼭 들어요' },
  { value: 'wanted', label: '듣고 싶어요' },
  { value: 'optional', label: '되면 좋아요' },
]
const toLevel = (v: string): Level => (v === 'required' || v === 'optional' ? v : 'wanted')

const MAX_COURSES = 20
const MAX_EXCLUDED = 20
const MAX_AREAS = 6
const MAX_AREA_COUNT = 6
// 영역 과목의 학점을 아직 모르니 한 과목을 3학점으로 어림한다
const AREA_COURSE_CREDITS = 3
const AREAS_SHOWN = 6
// 연세대 학기당 신청 상한은 계열에 따라 18·19학점, 직전 학기 평점 3.75 이상이면 3학점 더 (최대 22)
const MIN_CREDITS = 9
const MAX_CREDITS = 22
const SUGGESTIONS_SHOWN = 8

export function CoursePlanForm() {
  const router = useRouter()
  const me = useQuery(ME)
  const loggedOut = !me.loading && !me.data?.me
  const plan = useQuery(COURSE_PLAN, me.data?.me ? {} : skipToken)
  const info = plan.data?.coursePlan
  const noStatus = info != null && !info.hasStatus

  useEffect(() => {
    if (loggedOut) router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(COURSES_HREF)}`)
    else if (noStatus) router.replace(SEMESTER_HREF)
  }, [loggedOut, noStatus, router])

  if (loggedOut || noStatus || !info) {
    if (plan.error) {
      return <p className="mt-8 text-[14px] text-[#c2410c]">{errorMessage(plan.error)}</p>
    }
    return <p className="mt-8 text-[14px] text-muted">불러오는 중이에요.</p>
  }
  return <Fields key={`${info.year}-${info.term}`} info={info} />
}

function Fields({ info }: { info: Plan }) {
  const router = useRouter()
  const [picks, setPicks] = useState<Pick[]>(() =>
    info.selected
      .filter((s) => s.level !== 'excluded')
      .map((s) => ({ course: s.course, level: toLevel(s.level), isRetake: s.isRetake })),
  )
  const [excluded, setExcluded] = useState<Option[]>(() =>
    info.selected.filter((s) => s.level === 'excluded').map((s) => s.course),
  )
  const [areaPicks, setAreaPicks] = useState<AreaPick[]>(() =>
    info.selectedAreas.map((a) => ({ area: a.area, count: a.count })),
  )
  const [maxCredits, setMaxCredits] = useState(Math.min(info.maxCredits, MAX_CREDITS))
  const [serverError, setServerError] = useState<string | null>(null)
  const [save, { loading }] = useMutation(SAVE_COURSE_PLAN, { refetchQueries: ['CoursePlan'] })

  const picked = new Set(picks.map((p) => p.course.courseCodeId))
  const excludedIds = new Set(excluded.map((c) => c.courseCodeId))
  const full = picks.length >= MAX_COURSES
  const requiredCredits = sum(picks.filter((p) => p.level === 'required'))
  const totalCredits = sum(picks)
  const requiredOver = requiredCredits > maxCredits
  const areaCourses = areaPicks.reduce((n, a) => n + a.count, 0)
  const empty = picks.length === 0 && areaPicks.length === 0

  const touch = () => setServerError(null)
  const change = (next: Pick[]) => {
    setPicks(next)
    touch()
  }
  const add = (course: Option) => {
    if (picked.has(course.courseCodeId) || full) return
    setExcluded(excluded.filter((c) => c.courseCodeId !== course.courseCodeId))
    change([...picks, { course, level: 'wanted', isRetake: false }])
  }
  const exclude = (course: Option) => {
    if (excludedIds.has(course.courseCodeId) || excluded.length >= MAX_EXCLUDED) return
    setPicks(picks.filter((p) => p.course.courseCodeId !== course.courseCodeId))
    setExcluded([...excluded, course])
    touch()
  }
  const unexclude = (id: number) => {
    setExcluded(excluded.filter((c) => c.courseCodeId !== id))
    touch()
  }
  const setArea = (area: string, count: number) => {
    setAreaPicks(
      count <= 0
        ? areaPicks.filter((a) => a.area !== area)
        : areaPicks.some((a) => a.area === area)
          ? areaPicks.map((a) => (a.area === area ? { ...a, count } : a))
          : [...areaPicks, { area, count }],
    )
    touch()
  }
  const update = (id: number, patch: Partial<Pick>) =>
    change(picks.map((p) => (p.course.courseCodeId === id ? { ...p, ...patch } : p)))
  const remove = (id: number) => change(picks.filter((p) => p.course.courseCodeId !== id))

  const listNote =
    info.listYear != null
      ? `${info.listYear}학년도 ${info.listTerm}학기 개설 과목에서 골라요. ${info.year}학년도 ${info.term}학기 목록이 나오면 그 목록으로 바꿔요.`
      : '아직 고를 수 있는 개설 과목이 없어요.'

  return (
    <form
      className="mt-10 flex flex-col gap-10"
      aria-label={`${info.year}학년도 ${info.term}학기 과목`}
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        if (empty || requiredOver || loading) return
        setServerError(null)
        save({
          variables: {
            maxCredits,
            courses: [
              ...picks.map((p) => ({
                courseCodeId: p.course.courseCodeId,
                title: p.course.title,
                level: p.level,
                isRetake: p.isRetake,
              })),
              ...excluded.map((c) => ({
                courseCodeId: c.courseCodeId,
                title: c.title,
                level: 'excluded',
                isRetake: false,
              })),
            ],
            areas: areaPicks,
          },
        })
          .then(() => router.push(TIMES_HREF))
          .catch((error) => setServerError(errorMessage(error)))
      }}
    >
      <p className="-mb-4 text-[14px] leading-[1.7] text-muted">{listNote}</p>

      <MaxCredits
        value={maxCredits}
        required={requiredCredits}
        areaCourses={areaCourses}
        over={requiredOver}
        onChange={(v) => {
          setMaxCredits(v)
          touch()
        }}
      />

      {/* 모바일: 찾기, 고른 과목, 추천·영역 순서. 넓은 화면: 왼쪽에 찾기와 추천·영역, 오른쪽에 고른 과목 */}
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-[1fr_1.15fr] lg:grid-rows-[auto_1fr] lg:gap-x-12">
        <Search
          picked={picked}
          excluded={excludedIds}
          full={full}
          onAdd={add}
          onExclude={exclude}
        />
        <div className="order-last flex flex-col gap-8 lg:order-none lg:col-start-1 lg:row-start-2">
          <Suggestions
            options={info.suggestions.filter(
              (o) => !picked.has(o.courseCodeId) && !excludedIds.has(o.courseCodeId),
            )}
            full={full}
            onAdd={add}
          />
          <Areas options={info.areas} picks={areaPicks} onChange={setArea} />
        </div>

        <section
          aria-labelledby="picked-title"
          className="flex flex-col gap-4 lg:col-start-2 lg:row-span-2 lg:row-start-1"
        >
          <div className="flex items-baseline justify-between gap-3">
            <h2 id="picked-title" className="text-[14px] font-semibold text-ink">
              고른 과목 <span className="text-navy">{picks.length}</span>
              <span className="font-normal text-muted"> / {MAX_COURSES}</span>
            </h2>
            <p className="text-[13px] text-muted">
              전체 <span className="font-semibold text-ink tabular-nums">{totalCredits}</span>학점
            </p>
          </div>

          {picks.length === 0 ? (
            <p className="rounded-[12px] border border-dashed border-[#d9dfe8] px-5 py-10 text-center text-[14px] leading-[1.7] text-muted">
              과목을 눌러 담거나, 영역에서 몇 과목 들을지 골라요.
              <br />
              최대 학점보다 많이 담아도 돼요. 그중에서 시간표를 짜요.
            </p>
          ) : (
            <ul className="flex flex-col gap-3">
              {picks.map((p) => (
                <PickRow
                  key={p.course.courseCodeId}
                  pick={p}
                  onLevel={(level) => update(p.course.courseCodeId, { level })}
                  onRetake={(isRetake) => update(p.course.courseCodeId, { isRetake })}
                  onRemove={() => remove(p.course.courseCodeId)}
                />
              ))}
            </ul>
          )}

          {excluded.length > 0 && (
            <div className="mt-2">
              <h3 className="text-[14px] font-semibold text-ink">
                안 들을 과목 <span className="font-normal text-muted">{excluded.length}</span>
              </h3>
              <p className="mt-1 text-[13px] text-muted">시간표에 이 과목은 넣지 않아요.</p>
              <ul className="mt-3 flex flex-wrap gap-2">
                {excluded.map((c) => (
                  <li key={c.courseCodeId}>
                    <span className="flex h-9 items-center gap-1 rounded-full bg-[#f1f4f8] pl-3.5 pr-1 text-[13px] text-muted">
                      <span className="line-through decoration-[#a0a8b6]">{c.title}</span>
                      <button
                        type="button"
                        onClick={() => unexclude(c.courseCodeId)}
                        aria-label={`${c.title} 안 들을래요 취소`}
                        className="flex size-7 items-center justify-center rounded-full hover:bg-white hover:text-ink"
                      >
                        ×
                      </button>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      </div>

      <div className="flex flex-col gap-3 border-t border-line pt-8 sm:flex-row sm:items-center">
        <Link
          href={SEMESTER_HREF}
          className="flex h-13 items-center justify-center rounded-full border border-[#d9dfe8] px-8 text-[16px] text-ink transition-colors hover:border-navy"
        >
          이전
        </Link>
        <button
          type="submit"
          disabled={empty || requiredOver || loading}
          className="h-13 w-full rounded-full bg-navy px-10 text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd] sm:w-auto"
        >
          {loading ? '저장하는 중' : '다음'}
        </button>
        <p aria-live="polite" className="text-[14px]">
          {serverError ? (
            <span role="alert" className="text-[#c2410c]">
              {serverError}
            </span>
          ) : null}
        </p>
      </div>
    </form>
  )
}

const sum = (picks: Pick[]) => picks.reduce((n, p) => n + p.course.credits, 0)

function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(timer)
  }, [value, ms])
  return debounced
}

function Search({
  picked,
  excluded,
  full,
  onAdd,
  onExclude,
}: {
  picked: Set<number>
  excluded: Set<number>
  full: boolean
  onAdd: (course: Option) => void
  onExclude: (course: Option) => void
}) {
  const id = useId()
  const [text, setText] = useState('')
  const query = useDebounced(text.trim(), 250)
  const ready = query.replace(/\s/g, '').length >= 2
  const result = useQuery(SEARCH_COURSES, ready ? { variables: { query } } : skipToken)
  const options = ready ? (result.data?.searchCourses ?? []) : []

  return (
    <section>
      <label htmlFor={id} className="block text-[14px] font-semibold text-ink">
        과목 찾기
      </label>
      <div className="mt-2 flex h-13 items-center rounded-[10px] border border-[#d9dfe8] bg-white transition-colors focus-within:border-navy">
        <svg aria-hidden viewBox="0 0 20 20" className="ml-4 size-5 shrink-0 text-muted">
          <circle cx="9" cy="9" r="6" fill="none" stroke="currentColor" strokeWidth="1.8" />
          <path d="m13.5 13.5 4 4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
        <input
          id={id}
          type="search"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="과목 이름이나 학정 번호"
          autoComplete="off"
          className="h-full min-w-0 flex-1 bg-transparent px-3 text-[16px] text-ink outline-none placeholder:text-[#a0a8b6]"
        />
        {text && (
          <button
            type="button"
            onClick={() => setText('')}
            aria-label="검색어 지우기"
            className="mr-2 flex size-9 items-center justify-center rounded-full text-muted hover:bg-[#f1f4f8]"
          >
            ×
          </button>
        )}
      </div>

      {ready && (
        <div aria-live="polite" className="mt-3">
          {result.loading && options.length === 0 ? (
            <p className="text-[13px] text-muted">찾는 중이에요.</p>
          ) : result.error ? (
            <p className="text-[13px] text-[#c2410c]">{errorMessage(result.error)}</p>
          ) : options.length === 0 ? (
            <p className="text-[13px] text-muted">맞는 과목이 없어요.</p>
          ) : (
            <ul className="max-h-[360px] divide-y divide-line overflow-y-auto rounded-[12px] border border-line">
              {options.map((o) => (
                <li key={`${o.courseCodeId}-${o.title}`}>
                  <OptionRow
                    option={o}
                    added={picked.has(o.courseCodeId)}
                    excluded={excluded.has(o.courseCodeId)}
                    full={full}
                    onAdd={onAdd}
                    onExclude={onExclude}
                  />
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  )
}

function OptionRow({
  option,
  added,
  excluded,
  full,
  onAdd,
  onExclude,
}: {
  option: Option
  added: boolean
  excluded: boolean
  full: boolean
  onAdd: (course: Option) => void
  onExclude: (course: Option) => void
}) {
  return (
    <div className="flex items-center gap-2 py-2 pl-4 pr-2">
      <div className={`min-w-0 flex-1 ${excluded ? 'opacity-50' : ''}`}>
        <p className="flex items-center gap-2">
          <span className="truncate text-[15px] font-medium text-ink">{option.title}</span>
          {option.isMyMajor && (
            <span className="shrink-0 rounded-full bg-[#e8eef7] px-2 py-0.5 text-[11px] font-semibold text-navy">
              내 전공
            </span>
          )}
        </p>
        <p className="mt-0.5 truncate text-[12px] text-muted">{meta(option)}</p>
      </div>
      {added || excluded ? (
        <span className="shrink-0 px-3 text-[13px] text-muted">
          {added ? '담았어요' : '안 들어요'}
        </span>
      ) : (
        <>
          <button
            type="button"
            onClick={() => onExclude(option)}
            aria-label={`${option.title} 안 들을래요`}
            className="h-9 shrink-0 rounded-full px-3 text-[13px] text-muted transition-colors hover:bg-[#f1f4f8] hover:text-ink"
          >
            안 들을래요
          </button>
          <button
            type="button"
            disabled={full}
            onClick={() => onAdd(option)}
            aria-label={`${option.title} 담기`}
            className="h-9 shrink-0 rounded-full bg-[#e8eef7] px-3.5 text-[13px] font-semibold text-navy transition-colors hover:bg-navy hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
          >
            + 담기
          </button>
        </>
      )}
    </div>
  )
}

const meta = (o: Option) =>
  [o.code, `${o.credits}학점`, o.classification, o.departmentName].filter(Boolean).join(' · ')

function Suggestions({
  options,
  full,
  onAdd,
}: {
  options: Option[]
  full: boolean
  onAdd: (course: Option) => void
}) {
  const [all, setAll] = useState(false)
  if (options.length === 0) return null
  const shown = all ? options : options.slice(0, SUGGESTIONS_SHOWN)
  return (
    <section aria-labelledby="suggest-title">
      <h2 id="suggest-title" className="text-[14px] font-semibold text-ink">
        내 전공 추천
      </h2>
      <p className="mt-1 text-[13px] text-muted">
        누르면 담겨요. 내 학년 과목이 먼저, 그다음 아래 학년 과목이에요.
      </p>
      <ul className="mt-3 flex flex-wrap gap-2">
        {shown.map((o) => (
          <li key={`${o.courseCodeId}-${o.title}`}>
            <button
              type="button"
              disabled={full}
              onClick={() => onAdd(o)}
              title={meta(o)}
              className="flex h-10 items-center gap-1.5 rounded-full border border-[#d9dfe8] bg-white px-4 text-[14px] text-ink transition-colors hover:border-navy hover:text-navy disabled:cursor-not-allowed disabled:opacity-50"
            >
              <span aria-hidden className="text-navy">
                +
              </span>
              {o.title}
              <span className="text-[12px] text-muted">
                {o.classification} {o.credits}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {options.length > SUGGESTIONS_SHOWN && (
        <button
          type="button"
          onClick={() => setAll(!all)}
          className="mt-3 text-[13px] font-semibold text-navy hover:underline"
        >
          {all ? '접기' : `${options.length - SUGGESTIONS_SHOWN}개 더 보기`}
        </button>
      )}
    </section>
  )
}

function PickRow({
  pick,
  onLevel,
  onRetake,
  onRemove,
}: {
  pick: Pick
  onLevel: (level: Level) => void
  onRetake: (isRetake: boolean) => void
  onRemove: () => void
}) {
  const { course } = pick
  return (
    <li
      className={`rounded-[12px] border bg-white p-4 transition-colors ${
        pick.level === 'required' ? 'border-navy' : 'border-line'
      }`}
    >
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="truncate text-[15px] font-semibold text-ink">{course.title}</p>
          <p className="mt-0.5 truncate text-[12px] text-muted">{meta(course)}</p>
        </div>
        <button
          type="button"
          onClick={onRemove}
          aria-label={`${course.title} 빼기`}
          className="-mr-1 -mt-1 flex size-8 shrink-0 items-center justify-center rounded-full text-[18px] text-muted hover:bg-[#f1f4f8] hover:text-ink"
        >
          ×
        </button>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <div
          role="radiogroup"
          aria-label={`${course.title} 얼마나 듣고 싶은지`}
          className="flex h-9 flex-1 rounded-full bg-[#f1f4f8] p-0.5"
        >
          {LEVELS.map((l) => {
            const checked = pick.level === l.value
            return (
              <button
                key={l.value}
                type="button"
                role="radio"
                aria-checked={checked}
                onClick={() => onLevel(l.value)}
                className={`flex-1 whitespace-nowrap rounded-full px-2 text-[13px] transition-colors ${
                  checked ? 'bg-navy font-semibold text-white' : 'text-muted hover:text-ink'
                }`}
              >
                {l.label}
              </button>
            )
          })}
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={pick.isRetake}
          onClick={() => onRetake(!pick.isRetake)}
          className={`h-9 shrink-0 rounded-full border px-3 text-[13px] transition-colors ${
            pick.isRetake
              ? 'border-navy bg-[#e8eef7] font-semibold text-navy'
              : 'border-[#d9dfe8] text-muted hover:border-navy'
          }`}
        >
          {pick.isRetake ? '✓ 재수강' : '재수강'}
        </button>
      </div>
    </li>
  )
}

function Areas({
  options,
  picks,
  onChange,
}: {
  options: Area[]
  picks: AreaPick[]
  onChange: (area: string, count: number) => void
}) {
  const [all, setAll] = useState(false)
  if (options.length === 0) return null
  const countOf = (name: string) => picks.find((p) => p.area === name)?.count ?? 0
  const full = picks.length >= MAX_AREAS
  // 고른 영역은 접어도 보이게 한다
  const shown = all
    ? options
    : options.filter((o, i) => i < AREAS_SHOWN || countOf(o.name) > 0)
  return (
    <section aria-labelledby="areas-title">
      <h2 id="areas-title" className="text-[14px] font-semibold text-ink">
        영역으로 채우기
      </h2>
      <p className="mt-1 text-[13px] text-muted">
        과목은 안 정했지만 이 영역에서 들을 거라면 눌러요. 몇 과목인지만 정하면 돼요.
      </p>
      <ul className="mt-3 flex flex-wrap gap-2">
        {shown.map((o) => {
          const count = countOf(o.name)
          const max = Math.min(MAX_AREA_COUNT, o.courseCount)
          const label = o.isMajor ? `내 ${o.label}` : o.label
          return (
            <li key={o.name}>
              {count === 0 ? (
                <button
                  type="button"
                  disabled={full}
                  onClick={() => onChange(o.name, 1)}
                  title={`과목 ${o.courseCount}개`}
                  className="flex h-10 items-center gap-1.5 rounded-full border border-[#d9dfe8] bg-white px-4 text-[14px] text-ink transition-colors hover:border-navy hover:text-navy disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <span aria-hidden className="text-navy">
                    +
                  </span>
                  {label}
                </button>
              ) : (
                <span className="flex h-10 items-center rounded-full border border-navy bg-[#e8eef7] pl-4 pr-1 text-[14px] font-semibold text-navy">
                  {label}
                  <button
                    type="button"
                    onClick={() => onChange(o.name, count - 1)}
                    aria-label={`${label} 한 과목 줄이기`}
                    className="ml-2 flex size-8 items-center justify-center rounded-full text-[16px] hover:bg-white"
                  >
                    −
                  </button>
                  <span className="min-w-[3.2em] text-center tabular-nums" aria-live="polite">
                    {count}과목
                  </span>
                  <button
                    type="button"
                    disabled={count >= max}
                    onClick={() => onChange(o.name, count + 1)}
                    aria-label={`${label} 한 과목 늘리기`}
                    className="flex size-8 items-center justify-center rounded-full text-[16px] hover:bg-white disabled:opacity-40"
                  >
                    +
                  </button>
                </span>
              )}
            </li>
          )
        })}
      </ul>
      {options.length > AREAS_SHOWN && (
        <button
          type="button"
          onClick={() => setAll(!all)}
          className="mt-3 text-[13px] font-semibold text-navy hover:underline"
        >
          {all ? '접기' : '다른 영역 보기'}
        </button>
      )}
    </section>
  )
}

function MaxCredits({
  value,
  required,
  areaCourses,
  over,
  onChange,
}: {
  value: number
  required: number
  areaCourses: number
  over: boolean
  onChange: (value: number) => void
}) {
  const id = useId()
  return (
    <div
      className={`flex flex-col gap-4 rounded-[12px] border px-5 py-4 sm:flex-row sm:items-center sm:justify-between ${
        over ? 'border-[#c2410c] bg-[#fff7f3]' : 'border-line bg-[#f5f7fa]'
      }`}
    >
      <div>
        <p id={id} className="text-[15px] font-semibold text-ink">
          이번 학기 최대 학점
        </p>
        <p className="mt-1 text-[13px] text-muted">
          보통 18·19학점, 직전 학기 평점 3.75 이상이면 3학점 더 (1학년 제외)
        </p>
        <p className={`mt-1 text-[13px] ${over ? 'font-semibold text-[#c2410c]' : 'text-muted'}`}>
          {over
            ? `꼭 듣는 과목만 ${required}학점이에요. 최대 학점을 늘리거나 '듣고 싶어요'로 바꿔 주세요.`
            : areaCourses > 0
              ? required + areaCourses * AREA_COURSE_CREDITS > value
                ? `꼭 듣는 과목 ${required}학점에 영역 ${areaCourses}과목(약 ${areaCourses * AREA_COURSE_CREDITS}학점)을 더하면 최대 학점을 넘을 수 있어요.`
                : `꼭 듣는 과목 ${required}학점, 영역에서 ${areaCourses}과목(약 ${areaCourses * AREA_COURSE_CREDITS}학점)을 넣고 남은 학점은 다른 과목으로 채워요.`
              : `꼭 듣는 과목 ${required}학점. 남은 ${value - required}학점은 다른 과목으로 채워요.`}
        </p>
      </div>
      <div
        role="group"
        aria-labelledby={id}
        className="flex h-11 shrink-0 items-center justify-between rounded-[10px] border border-[#d9dfe8] bg-white px-1 sm:w-[160px]"
      >
        <button
          type="button"
          disabled={value <= MIN_CREDITS}
          onClick={() => onChange(value - 1)}
          aria-label="최대 학점 1학점 줄이기"
          className="flex size-9 items-center justify-center rounded-[8px] text-[18px] text-navy hover:bg-[#e8eef7] disabled:opacity-40"
        >
          −
        </button>
        <span className="text-[15px] font-semibold text-ink tabular-nums" aria-live="polite">
          {value}학점
        </span>
        <button
          type="button"
          disabled={value >= MAX_CREDITS}
          onClick={() => onChange(value + 1)}
          aria-label="최대 학점 1학점 늘리기"
          className="flex size-9 items-center justify-center rounded-[8px] text-[18px] text-navy hover:bg-[#e8eef7] disabled:opacity-40"
        >
          +
        </button>
      </div>
    </div>
  )
}
