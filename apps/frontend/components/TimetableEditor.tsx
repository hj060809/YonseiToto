'use client'

import { skipToken, useApolloClient, useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useRef, useState } from 'react'
import type { TimetableDraftQuery } from '@/__generated__/graphql'
import {
  colorMap,
  type GridCourse,
  highlights,
  overlaps,
  draftLabel,
  peopleText,
  sectionCode,
  SourceBadge,
  slotText,
  WeekGrid,
} from '@/components/timetable/shared'
import { ME } from '@/graphql/client/auth/queries'
import { SEARCH_COURSES } from '@/graphql/client/plan/queries'
import {
  CREATE_TIMETABLE_DRAFT,
  RENAME_TIMETABLE_DRAFT,
  SAVE_TIMETABLE_DRAFT,
} from '@/graphql/client/timetable/mutations'
import {
  COURSE_SECTIONS,
  TIMETABLE_DRAFT,
  TIMETABLE_DRAFT_PREVIEW,
  TIMETABLE_DRAFTS,
} from '@/graphql/client/timetable/queries'
import { errorMessage } from '@/libs/graphqlError'
import {
  clearNewTimetable,
  type NewTimetable,
  readNewTimetable,
  saveNewTimetableOnExit,
  writeNewTimetable,
} from '@/libs/newTimetable'
import { editHref, LOGIN_HREF, mileageHref, NEW_TIMETABLE_HREF, RESULTS_HREF } from '@/libs/routes'

type Draft = TimetableDraftQuery['timetableDraft']
type Course = Draft['courses'][number]

/**
 * 내 시간표 하나(id)를 직접 고친다. 바꿀 때마다 바로 저장한다.
 * fresh 면 후보에서 고른, 아직 저장하지 않은 시간표다. 이 화면을 나갈 때 내 시간표로 저장한다.
 */
export function TimetableEditor({ id, fresh = false }: { id: number | null; fresh?: boolean }) {
  const router = useRouter()
  const me = useQuery(ME)
  const loggedOut = !me.loading && !me.data?.me
  const draft = useQuery(
    TIMETABLE_DRAFT,
    me.data?.me && id && !fresh ? { variables: { id }, fetchPolicy: 'network-only' } : skipToken,
  )
  const client = useApolloClient()
  // 새 시간표. sessionStorage 는 브라우저에서만 읽을 수 있다. undefined: 아직 안 읽음
  const [pending, setPending] = useState<NewTimetable | null | undefined>(undefined)
  const user = me.data?.me
  const opened = useRef(false)
  useEffect(() => {
    if (!fresh || !user || opened.current) return
    opened.current = true
    const value = readNewTimetable()
    if (!value) return setPending(null)
    // 분반 구성이 같은 시간표가 이미 있으면 (같은 후보를 다시 골랐거나, 나가면서 저장한 뒤 새로 고침)
    // 새로 만들지 않고 그것을 연다
    client
      .query({ query: TIMETABLE_DRAFTS, fetchPolicy: 'network-only' })
      .then((r) => {
        const found = r.data?.timetableDrafts.find((d) => sameSections(d.courses, value.sections))
        if (!found) return setPending(value)
        clearNewTimetable()
        router.replace(editHref(found.id))
      })
      .catch(() => setPending(value))
  }, [fresh, user, client, router])
  const preview = useQuery(
    TIMETABLE_DRAFT_PREVIEW,
    user && fresh && pending ? { variables: pending, fetchPolicy: 'network-only' } : skipToken,
  )

  useEffect(() => {
    if (loggedOut) {
      const here = fresh ? NEW_TIMETABLE_HREF : id ? editHref(id) : RESULTS_HREF
      router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(here)}`)
    }
  }, [loggedOut, router, id, fresh])

  if (fresh) {
    if (pending === null || preview.error) {
      return <Missing message={preview.error ? errorMessage(preview.error) : null} />
    }
    const info = preview.data?.timetableDraftPreview
    if (!pending || !info) return <p className="mt-8 text-[14px] text-muted">불러오는 중이에요.</p>
    return <Editor info={info} fresh={pending} />
  }

  const info = draft.data?.timetableDraft
  if (!id || draft.error) return <Missing message={draft.error ? errorMessage(draft.error) : null} />
  if (!info) return <p className="mt-8 text-[14px] text-muted">불러오는 중이에요.</p>
  return <Editor key={info.id} info={info} fresh={null} />
}

type SectionKey = { courseCodeId: number; division: number; practiceDivision?: number }

/** 분반 구성(과목, 분반, 실습 분반)이 같은가. 순서와 출처는 보지 않는다 */
export function sameSections(a: SectionKey[], b: SectionKey[]) {
  const key = (x: SectionKey) => `${x.courseCodeId}-${x.division}-${x.practiceDivision ?? 0}`
  const left = new Set(a.map(key))
  return left.size === new Set(b.map(key)).size && b.every((x) => left.has(key(x)))
}

function Missing({ message }: { message: string | null }) {
  return (
    <div className="mt-10 flex flex-col items-start gap-4">
      <p className="text-[15px] text-muted">{message ?? '고칠 시간표를 골라 주세요.'}</p>
      <Link
        href={RESULTS_HREF}
        className="inline-flex h-11 items-center rounded-full bg-navy px-6 text-[15px] font-semibold text-white"
      >
        내 시간표와 후보 보러 가기
      </Link>
    </div>
  )
}

/** 시간표 이름. 눌러서 바꾼다 (마이 페이지에서도 쓴다) */
export function NameField({ id, name }: { id: number; name: string }) {
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(name)
  const [error, setError] = useState<string | null>(null)
  const [rename, { loading }] = useMutation(RENAME_TIMETABLE_DRAFT)
  const submit = () => {
    if (value.trim() === name) return setEditing(false)
    rename({ variables: { id, name: value } })
      .then(() => {
        setEditing(false)
        setError(null)
      })
      .catch((e) => setError(errorMessage(e)))
  }
  if (!editing) {
    return (
      <button
        type="button"
        onClick={() => {
          setValue(name)
          setEditing(true)
        }}
        title="이름 바꾸기"
        className="text-[14px] font-semibold text-navy hover:underline"
      >
        {draftLabel(name)}
      </button>
    )
  }
  return (
    <form
      className="flex items-center gap-2"
      onSubmit={(e) => {
        e.preventDefault()
        submit()
      }}
    >
      <input
        // biome-ignore lint/a11y/noAutofocus: 이름 바꾸기를 누른 직후
        autoFocus
        value={value}
        maxLength={40}
        aria-label="시간표 이름"
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => e.key === 'Escape' && setEditing(false)}
        className="h-8 w-48 rounded-[8px] border border-line px-2 text-[14px] text-ink focus:border-navy"
      />
      <button type="submit" disabled={loading} className="text-[13px] font-semibold text-navy">
        저장
      </button>
      <button type="button" onClick={() => setEditing(false)} className="text-[13px] text-muted">
        취소
      </button>
      {error && <span className="text-[12px] text-[#c2410c]">{error}</span>}
    </form>
  )
}

function Editor({ info, fresh }: { info: Draft; fresh: NewTimetable | null }) {
  const router = useRouter()
  const client = useApolloClient()
  const [courses, setCourses] = useState<Course[]>(info.courses)
  const [selected, setSelected] = useState<number | null>(null)
  const [preview, setPreview] = useState<GridCourse | null>(null)
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(true)
  const [save, { loading: saving }] = useMutation(SAVE_TIMETABLE_DRAFT)
  const [create] = useMutation(CREATE_TIMETABLE_DRAFT, { refetchQueries: ['TimetableDrafts'] })
  const [confirming, setConfirming] = useState(false)
  const [leaving, setLeaving] = useState(false)

  const credits = courses.reduce((sum, c) => sum + c.credits, 0)
  const over = credits - info.maxCredits
  const color = colorMap(courses)
  const current = courses.find((c) => c.courseCodeId === selected) ?? null

  const sections = (list: Course[]) =>
    list.map((c) => ({
      courseCodeId: c.courseCodeId,
      division: c.division,
      practiceDivision: c.practiceDivision,
      source: c.source,
    }))

  // 새 시간표: 나갈 때 저장할 내용. 이미 저장했으면 null
  const unsaved = useRef<NewTimetable | null>(fresh)

  // 바꾼 것을 바로 보여 주고 저장한다. 새 시간표는 저장하지 않고 점검만 한다.
  // 서버가 거절하면 되돌린다
  const commit = (next: Course[]) => {
    const before = courses
    setCourses(next)
    setError(null)
    setSaved(false)
    const check = unsaved.current
      ? client
          .query({
            query: TIMETABLE_DRAFT_PREVIEW,
            variables: { sections: sections(next), candidate: unsaved.current.candidate },
            fetchPolicy: 'network-only',
          })
          .then(() => {
            if (!unsaved.current) return
            unsaved.current = { ...unsaved.current, sections: sections(next) }
            writeNewTimetable(unsaved.current)
          })
      : save({ variables: { id: info.id, sections: sections(next) } })
    check
      .then(() => setSaved(true))
      .catch((e) => {
        setCourses(before)
        setSaved(true)
        setError(errorMessage(e))
      })
  }

  // 내 시간표로 저장하고 id 를 돌려준다. 새 시간표는 이때 처음 만든다
  const persist = (confirm: boolean): Promise<number> => {
    const pending = unsaved.current
    if (!pending) {
      return save({ variables: { id: info.id, sections: sections(courses), confirm } }).then(
        () => info.id,
      )
    }
    unsaved.current = null
    return create({ variables: { ...pending, confirm } })
      .then((r) => {
        const id = r.data?.createTimetableDraft.id
        if (!id) throw new Error('시간표를 저장하지 못했어요.')
        clearNewTimetable()
        return id
      })
      .catch((e) => {
        unsaved.current = pending
        throw e
      })
  }

  // 새 시간표: 다른 화면으로 가면(내비게이션 링크 등) 그때 저장한다.
  // 개발 모드는 effect 를 한 번 껐다 켜므로, 정말 사라졌을 때만 저장하도록 한 박자 기다린다
  const mounted = useRef(false)
  useEffect(() => {
    mounted.current = true
    const onExit = () => {
      if (unsaved.current) saveNewTimetableOnExit(unsaved.current)
    }
    window.addEventListener('pagehide', onExit)
    return () => {
      mounted.current = false
      window.removeEventListener('pagehide', onExit)
      setTimeout(() => {
        const pending = unsaved.current
        if (mounted.current || !pending) return
        unsaved.current = null
        create({ variables: pending })
          .then(() => clearNewTimetable())
          .catch(() => {})
      })
    }
  }, [create])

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
            {fresh ? (
              <p className="text-[14px] font-semibold text-navy">{draftLabel(info.name)}</p>
            ) : (
              <NameField id={info.id} name={info.name} />
            )}
            <h2 className="mt-0.5 text-[22px] font-bold tracking-[-0.02em] text-ink">
              <span className={over > 0 ? 'text-[#c2410c]' : ''}>{credits}학점</span>
              <span className="text-[15px] font-semibold text-muted"> / 최대 {info.maxCredits}</span>
              {' · '}
              {courses.length}과목
            </h2>
            <p className="mt-0.5 text-[13px] text-muted" aria-live="polite">
              {saving || !saved
                ? fresh
                  ? '확인하는 중…'
                  : '저장하는 중…'
                : fresh
                  ? '이 화면을 나가면 내 시간표에 저장돼요. 과목 칸을 누르면 분반을 바꾸거나 뺄 수 있어요.'
                  : '바꿀 때마다 저장돼요. 과목 칸을 누르면 분반을 바꾸거나 뺄 수 있어요.'}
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
                          <span className="block truncate text-[12px] text-muted">
                            {sectionCode(c)} · {c.credits}학점 · {slotText(c.times)}
                          </span>
                          <span className="block truncate text-[12px] text-muted">{peopleText(c)}</span>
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

      <div className="flex flex-col gap-3 border-t border-line pt-6 sm:flex-row sm:items-center">
        <Link
          href={RESULTS_HREF}
          onClick={(e) => {
            // 새 시간표는 저장을 마친 뒤 넘어가야 목록에 바로 보인다
            if (!unsaved.current) return
            e.preventDefault()
            setLeaving(true)
            setError(null)
            persist(false)
              .then(() => router.push(RESULTS_HREF))
              .catch((err) => {
                setLeaving(false)
                setError(errorMessage(err))
              })
          }}
          className="flex h-13 items-center justify-center rounded-full border border-[#d9dfe8] px-8 text-[16px] text-ink transition-colors hover:border-navy"
        >
          {leaving ? '저장하는 중' : fresh ? '저장하고 내 시간표·후보 보기' : '내 시간표·후보 보기'}
        </Link>
        <button
          type="button"
          disabled={!courses.length || saving || !saved || confirming || leaving}
          onClick={() => {
            setConfirming(true)
            setError(null)
            persist(true)
              .then((id) => router.push(mileageHref(id)))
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
            {sectionCode(course)} · {course.credits}학점 · {slotText(course.times)}
          </p>
          <p className="text-[13px] text-muted">{peopleText(course)}</p>
        </div>
        <SourceBadge source={course.source} />
      </div>

      <p className="mt-1 text-[13px] font-semibold text-ink">분반 바꾸기</p>
      <Divisions
        list={list}
        loading={divisions.loading}
        current={course}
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
  current?: { division: number; practiceDivision: number }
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
        const now = d.division === current?.division && d.practiceDivision === current?.practiceDivision
        return (
          <li key={`${d.division}-${d.practiceDivision}`}>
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
              <span className="min-w-12 shrink-0 font-semibold text-ink">
                {d.division}분반{d.practiceDivision ? ` 실습 ${d.practiceDivision}` : ''}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate">{slotText(d.times)}</span>
                <span className="block truncate text-[12px] text-muted">{peopleText(d)}</span>
              </span>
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
