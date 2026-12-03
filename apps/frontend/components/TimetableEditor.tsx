'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useState } from 'react'
import type { TimetableDraftQuery } from '@/__generated__/graphql'
import {
  colorMap,
  type GridCourse,
  highlights,
  overlaps,
  SourceBadge,
  slotText,
  WeekGrid,
} from '@/components/timetable/shared'
import { ME } from '@/graphql/client/auth/queries'
import { SEARCH_COURSES } from '@/graphql/client/plan/queries'
import { SAVE_TIMETABLE_DRAFT } from '@/graphql/client/timetable/mutations'
import { COURSE_SECTIONS, TIMETABLE_DRAFT } from '@/graphql/client/timetable/queries'
import { errorMessage } from '@/libs/graphqlError'
import { EDIT_HREF, LOGIN_HREF, MILEAGE_HREF, RESULTS_HREF } from '@/libs/routes'

type Draft = TimetableDraftQuery['timetableDraft']
type Course = Draft['courses'][number]

/** 후보에서 고른 시간표를 직접 고친다. 바꿀 때마다 바로 저장한다. */
export function TimetableEditor() {
  const router = useRouter()
  const me = useQuery(ME)
  const loggedOut = !me.loading && !me.data?.me
  const draft = useQuery(
    TIMETABLE_DRAFT,
    me.data?.me ? { fetchPolicy: 'network-only' } : skipToken,
  )

  useEffect(() => {
    if (loggedOut) router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(EDIT_HREF)}`)
  }, [loggedOut, router])

  const info = draft.data?.timetableDraft
  if (draft.error) {
    return <p className="mt-8 text-[14px] text-[#c2410c]">{errorMessage(draft.error)}</p>
  }
  if (!info) return <p className="mt-8 text-[14px] text-muted">불러오는 중이에요.</p>
  if (!info.exists) {
    return (
      <div className="mt-10 flex flex-col items-start gap-4">
        <p className="text-[15px] text-muted">아직 고를 시간표가 없어요. 후보에서 하나를 골라 주세요.</p>
        <Link
          href={RESULTS_HREF}
          className="inline-flex h-11 items-center rounded-full bg-navy px-6 text-[15px] font-semibold text-white"
        >
          후보 보러 가기
        </Link>
      </div>
    )
  }
  return <Editor info={info} />
}

function Editor({ info }: { info: Draft }) {
  const router = useRouter()
  const [courses, setCourses] = useState<Course[]>(info.courses)
  const [selected, setSelected] = useState<number | null>(null)
  const [preview, setPreview] = useState<GridCourse | null>(null)
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(true)
  const [save, { loading: saving }] = useMutation(SAVE_TIMETABLE_DRAFT)
  const [confirming, setConfirming] = useState(false)

  const credits = courses.reduce((sum, c) => sum + c.credits, 0)
  const over = credits - info.maxCredits
  const color = colorMap(courses)
  const current = courses.find((c) => c.courseCodeId === selected) ?? null

  const sections = (list: Course[]) =>
    list.map((c) => ({ courseCodeId: c.courseCodeId, division: c.division, source: c.source }))

  // 바꾼 것을 바로 보여 주고 저장한다. 서버가 거절하면 되돌린다
  const commit = (next: Course[]) => {
    const before = courses
    setCourses(next)
    setError(null)
    setSaved(false)
    save({ variables: { sections: sections(next), candidate: info.candidate } })
      .then(() => setSaved(true))
      .catch((e) => {
        setCourses(before)
        setSaved(true)
        setError(errorMessage(e))
      })
  }

  const remove = (id: number) => {
    commit(courses.filter((c) => c.courseCodeId !== id))
    setSelected(null)
    setPreview(null)
  }
  const replace = (next: Course) => {
    commit(
      courses.map((c) => (c.courseCodeId === next.courseCodeId ? { ...next, source: c.source } : c)),
    )
    setPreview(null)
  }
  const add = (next: Course) => {
    commit([...courses, { ...next, source: 'manual' }])
    setPreview(null)
    setAdding(false)
    setSelected(next.courseCodeId)
  }

  return (
    <div className="mt-6 flex flex-col gap-6">
      <section className="rounded-[20px] border border-line bg-white p-5 shadow-[0_8px_30px_rgba(0,40,90,0.06)] md:px-7 md:py-6">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-[22px] font-bold tracking-[-0.02em] text-ink">
              {info.candidate && <span className="text-navy">{info.candidate}안 · </span>}
              <span className={over > 0 ? 'text-[#c2410c]' : ''}>{credits}학점</span>
              <span className="text-[15px] font-semibold text-muted"> / 최대 {info.maxCredits}</span>
              {' · '}
              {courses.length}과목
            </h2>
            <p className="mt-0.5 text-[13px] text-muted" aria-live="polite">
              {saving || !saved ? '저장하는 중…' : '바꿀 때마다 저장돼요. 과목 칸을 누르면 분반을 바꾸거나 뺄 수 있어요.'}
            </p>
          </div>
          <ul className="flex flex-wrap gap-1.5">
            {highlights(courses).map((t) => (
              <li
                key={t}
                className="rounded-full bg-[#e8eef7] px-3 py-1 text-[13px] font-semibold text-navy"
              >
                {t}
              </li>
            ))}
          </ul>
        </header>

        {over > 0 && (
          <p className="mt-3 rounded-[10px] bg-[#fff7f3] px-3 py-2 text-[13px] text-[#9a3f0c]">
            최대 학점보다 {over}학점 많아요. 과목을 빼거나 2단계에서 최대 학점을 늘려 주세요.
          </p>
        )}
        {error && (
          <p role="alert" className="mt-3 rounded-[10px] bg-[#fff7f3] px-3 py-2 text-[13px] text-[#9a3f0c]">
            {error}
          </p>
        )}

        <div className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-[1.6fr_1fr] lg:gap-8">
          <WeekGrid
            courses={courses}
            color={color}
            preview={preview}
            selected={selected}
            onSelect={(c) => {
              setAdding(false)
              setPreview(null)
              setSelected(c.courseCodeId === selected ? null : c.courseCodeId)
            }}
            rowHeight="2.2rem"
          />

          <div className="flex min-w-0 flex-col gap-4">
            {current ? (
              <CoursePanel
                course={current}
                others={courses.filter((c) => c.courseCodeId !== current.courseCodeId)}
                onPreview={setPreview}
                onReplace={replace}
                onRemove={() => remove(current.courseCodeId)}
                onClose={() => {
                  setSelected(null)
                  setPreview(null)
                }}
              />
            ) : adding ? (
              <AddPanel
                courses={courses}
                onPreview={setPreview}
                onAdd={add}
                onClose={() => {
                  setAdding(false)
                  setPreview(null)
                }}
              />
            ) : (
              <>
                <ul className="flex max-h-[19rem] flex-col gap-1 overflow-y-auto pr-2 [scrollbar-width:thin]">
                  {courses.map((c) => (
                    <li key={c.courseCodeId} className="group flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => setSelected(c.courseCodeId)}
                        className="flex min-w-0 flex-1 items-center gap-2.5 rounded-[10px] px-1.5 py-1.5 text-left hover:bg-[#f5f7fa]"
                      >
                        <span
                          aria-hidden
                          className={`h-7 w-1.5 shrink-0 rounded-full border-l-[6px] ${color.get(c.courseCodeId)}`}
                        />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[14px] font-semibold text-ink">{c.title}</span>
                          <span className="text-[12px] text-muted">
                            {c.division}분반 · {c.credits}학점 · {slotText(c.times)}
                          </span>
                        </span>
                        <SourceBadge source={c.source} />
                      </button>
                      <button
                        type="button"
                        onClick={() => remove(c.courseCodeId)}
                        aria-label={`${c.title} 빼기`}
                        className="flex size-8 shrink-0 items-center justify-center rounded-full text-[18px] text-[#a0a8b6] hover:bg-[#fde8e7] hover:text-[#b42318]"
                      >
                        ×
                      </button>
                    </li>
                  ))}
                  {courses.length === 0 && (
                    <li className="py-6 text-center text-[14px] text-muted">과목이 없어요. 아래에서 더해 주세요.</li>
                  )}
                </ul>
                <button
                  type="button"
                  onClick={() => setAdding(true)}
                  className="h-11 rounded-full border border-dashed border-navy/50 text-[14px] font-semibold text-navy hover:bg-[#f2f6fb]"
                >
                  + 과목 더하기
                </button>
              </>
            )}
          </div>
        </div>
      </section>

      {info.fake && (
        <p className="rounded-[12px] bg-[#f5f7fa] p-4 text-[13px] leading-[1.7] text-muted">
          테스트용 가짜 강의 시간으로 만든 시간표예요. 실제 시간과 달라요.
        </p>
      )}

      <div className="flex flex-col gap-3 border-t border-line pt-6 sm:flex-row sm:items-center">
        <Link
          href={RESULTS_HREF}
          className="flex h-13 items-center justify-center rounded-full border border-[#d9dfe8] px-8 text-[16px] text-ink transition-colors hover:border-navy"
        >
          후보 다시 보기
        </Link>
        <button
          type="button"
          disabled={!courses.length || saving || confirming}
          onClick={() => {
            setConfirming(true)
            setError(null)
            save({ variables: { sections: sections(courses), candidate: info.candidate, confirm: true } })
              .then(() => router.push(MILEAGE_HREF))
              .catch((e) => {
                setConfirming(false)
                setError(errorMessage(e))
              })
          }}
          className="h-13 w-full rounded-full bg-navy px-10 text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd] sm:w-auto"
        >
          {confirming ? '넘어가는 중' : '이 시간표로 마일리지 배분하기'}
        </button>
      </div>
    </div>
  )
}

/** 고른 과목: 분반 바꾸기, 빼기 */
function CoursePanel({
  course,
  others,
  onPreview,
  onReplace,
  onRemove,
  onClose,
}: {
  course: Course
  others: Course[]
  onPreview: (c: GridCourse | null) => void
  onReplace: (c: Course) => void
  onRemove: () => void
  onClose: () => void
}) {
  const divisions = useQuery(COURSE_SECTIONS, { variables: { courseCodeId: course.courseCodeId } })
  const list = divisions.data?.courseSections ?? []

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <p className="text-[16px] font-bold text-ink">{course.title}</p>
          <p className="mt-0.5 text-[13px] text-muted">
            {course.division}분반 · {course.credits}학점 · {slotText(course.times)}
          </p>
        </div>
        <SourceBadge source={course.source} />
      </div>

      <p className="mt-1 text-[13px] font-semibold text-ink">분반 바꾸기</p>
      <Divisions
        list={list}
        loading={divisions.loading}
        current={course.division}
        others={others}
        onPreview={onPreview}
        onPick={onReplace}
      />

      <div className="mt-1 flex gap-2">
        <button
          type="button"
          onClick={onClose}
          className="h-10 flex-1 rounded-full border border-[#d9dfe8] text-[14px] text-ink hover:border-navy"
        >
          닫기
        </button>
        <button
          type="button"
          onClick={onRemove}
          className="h-10 flex-1 rounded-full border border-[#f3c19c] text-[14px] font-semibold text-[#b42318] hover:bg-[#fff7f3]"
        >
          시간표에서 빼기
        </button>
      </div>
    </div>
  )
}

/** 분반 목록. 올려 두면 시간표에 미리 보이고, 겹치는 분반은 고를 수 없다. */
function Divisions({
  list,
  loading,
  current,
  others,
  onPreview,
  onPick,
}: {
  list: Course[]
  loading: boolean
  current?: number
  others: Course[]
  onPreview: (c: GridCourse | null) => void
  onPick: (c: Course) => void
}) {
  if (loading) return <p className="text-[13px] text-muted">분반을 불러오는 중이에요.</p>
  if (!list.length) return <p className="text-[13px] text-muted">이번 학기에 열린 분반이 없어요.</p>
  const taken = others.flatMap((c) => c.times)
  return (
    <ul className="flex max-h-[14rem] flex-col gap-1 overflow-y-auto pr-2 [scrollbar-width:thin]">
      {list.map((d) => {
        const clash = overlaps(taken, d.times)
        const now = d.division === current
        return (
          <li key={d.division}>
            <button
              type="button"
              disabled={clash || now}
              onMouseEnter={() => onPreview(d)}
              onMouseLeave={() => onPreview(null)}
              onFocus={() => onPreview(d)}
              onBlur={() => onPreview(null)}
              onClick={() => onPick(d)}
              className={`flex w-full items-center gap-2 rounded-[10px] border px-3 py-2 text-left text-[13px] transition-colors ${
                now
                  ? 'border-navy bg-[#f2f6fb]'
                  : clash
                    ? 'cursor-not-allowed border-line bg-[#fafafa] text-muted'
                    : 'border-line hover:border-navy'
              }`}
            >
              <span className="w-12 shrink-0 font-semibold text-ink">{d.division}분반</span>
              <span className="min-w-0 flex-1 truncate">{slotText(d.times)}</span>
              {now ? (
                <span className="shrink-0 text-[12px] font-semibold text-navy">지금</span>
              ) : clash ? (
                <span className="shrink-0 text-[12px] font-semibold text-[#b42318]">겹침</span>
              ) : null}
            </button>
          </li>
        )
      })}
    </ul>
  )
}

function useDebounced<T>(value: T, ms = 250) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(timer)
  }, [value, ms])
  return debounced
}

/** 과목 찾아서 더하기 */
function AddPanel({
  courses,
  onPreview,
  onAdd,
  onClose,
}: {
  courses: Course[]
  onPreview: (c: GridCourse | null) => void
  onAdd: (c: Course) => void
  onClose: () => void
}) {
  const [text, setText] = useState('')
  const [picked, setPicked] = useState<{ id: number; title: string } | null>(null)
  const query = useDebounced(text.trim())
  const ready = query.length >= 2
  const found = useQuery(SEARCH_COURSES, ready ? { variables: { query } } : skipToken)
  const divisions = useQuery(
    COURSE_SECTIONS,
    picked ? { variables: { courseCodeId: picked.id } } : skipToken,
  )
  const have = new Set(courses.map((c) => c.courseCodeId))

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <p className="text-[16px] font-bold text-ink">과목 더하기</p>
        <button type="button" onClick={onClose} className="text-[13px] text-muted hover:text-ink">
          닫기
        </button>
      </div>

      {picked ? (
        <>
          <button
            type="button"
            onClick={() => {
              setPicked(null)
              onPreview(null)
            }}
            className="self-start text-[13px] text-navy hover:underline"
          >
            ‹ 다른 과목 찾기
          </button>
          <p className="text-[14px] font-semibold text-ink">{picked.title}: 분반 고르기</p>
          <Divisions
            list={divisions.data?.courseSections ?? []}
            loading={divisions.loading}
            others={courses}
            onPreview={onPreview}
            onPick={onAdd}
          />
        </>
      ) : (
        <>
          <input
            type="search"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="과목 이름이나 학정 번호"
            aria-label="과목 찾기"
            // biome-ignore lint/a11y/noAutofocus: 더하기를 누른 뒤 바로 입력
            autoFocus
            className="h-11 rounded-[10px] border border-line px-3 text-[14px] focus:border-navy"
          />
          <ul className="flex max-h-[16rem] flex-col gap-1 overflow-y-auto pr-2 [scrollbar-width:thin]">
            {!ready && <li className="text-[13px] text-muted">두 글자 이상 적어 주세요.</li>}
            {ready && found.loading && <li className="text-[13px] text-muted">찾는 중이에요.</li>}
            {ready && found.data?.searchCourses.length === 0 && (
              <li className="text-[13px] text-muted">찾은 과목이 없어요.</li>
            )}
            {found.data?.searchCourses.map((o) => {
              const inside = have.has(o.courseCodeId)
              return (
                <li key={o.courseCodeId}>
                  <button
                    type="button"
                    disabled={inside}
                    onClick={() => setPicked({ id: o.courseCodeId, title: o.title })}
                    className="flex w-full items-center gap-2 rounded-[10px] px-2 py-2 text-left hover:bg-[#f5f7fa] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[14px] font-semibold text-ink">{o.title}</span>
                      <span className="text-[12px] text-muted">
                        {o.code} · {o.credits}학점 · {o.classification}
                        {o.isMyMajor && ' · 내 전공'}
                      </span>
                    </span>
                    <span className="shrink-0 text-[12px] text-muted">{inside ? '들어 있음' : '›'}</span>
                  </button>
                </li>
              )
            })}
          </ul>
        </>
      )}
    </div>
  )
}
