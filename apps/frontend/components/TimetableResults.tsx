'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useRef, useState } from 'react'
import { TimetableCandidates } from '@/components/TimetableCandidates'
import { sameSections } from '@/components/TimetableEditor'
import { draftLabel } from '@/components/timetable/shared'
import { ME } from '@/graphql/client/auth/queries'
import {
  DELETE_TIMETABLE_DRAFT,
  PREPARE_TIMETABLE,
} from '@/graphql/client/timetable/mutations'
import { TIMETABLE_DRAFTS } from '@/graphql/client/timetable/queries'
import { errorMessage } from '@/libs/graphqlError'
import { writeNewTimetable } from '@/libs/newTimetable'
import {
  COURSES_HREF,
  editHref,
  LOGIN_HREF,
  mileageHref,
  NEW_TIMETABLE_HREF,
  PRIORITIES_HREF,
  RESULTS_HREF,
} from '@/libs/routes'

// 한 학기에 만들 수 있는 시간표 수 (백엔드 libs/plan/draft.py 의 MAX_TIMETABLES)
const MAX_DRAFTS = 5

/** 저장한 1~4단계로 시간표 후보를 만들어 크게 보여 준다. 고르면 새 시간표가 생긴다. */
export function TimetableResults() {
  const router = useRouter()
  const me = useQuery(ME)
  const loggedOut = !me.loading && !me.data?.me
  const [prepare, { data, loading, error, called }] = useMutation(PREPARE_TIMETABLE)
  const started = useRef(false)
  const draftsQuery = useQuery(
    TIMETABLE_DRAFTS,
    me.data?.me ? { fetchPolicy: 'network-only' } : skipToken,
  )
  const drafts = draftsQuery.data?.timetableDrafts ?? []
  const [deleteDraft] = useMutation(DELETE_TIMETABLE_DRAFT, { refetchQueries: ['TimetableDrafts'] })
  const [pickError, setPickError] = useState<string | null>(null)

  useEffect(() => {
    if (loggedOut) {
      router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(RESULTS_HREF)}`)
      return
    }
    // 화면에 들어오면 한 번만 만든다 (개발 모드의 effect 두 번 실행 막기)
    if (me.data?.me && !started.current) {
      started.current = true
      prepare().catch(() => {})
    }
  }, [loggedOut, me.data?.me, prepare, router])

  const back = (
    <Link
      href={PRIORITIES_HREF}
      className="inline-flex h-11 items-center rounded-full border border-[#d9dfe8] px-6 text-[15px] text-ink transition-colors hover:border-navy"
    >
      조건 고치기
    </Link>
  )

  if (error) {
    return (
      <div className="mt-10 flex flex-col items-start gap-4">
        <p className="text-[14px] text-[#c2410c]">{errorMessage(error)}</p>
        {back}
      </div>
    )
  }
  const prep = data?.prepareTimetable
  if (!called || loading || !prep) {
    return (
      <div className="mt-16 flex flex-col items-center gap-4 py-16" aria-live="polite">
        <span className="size-10 animate-spin rounded-full border-4 border-[#e8eef7] border-t-navy" />
        <p className="text-[15px] text-muted">시간표를 찾는 중이에요.</p>
      </div>
    )
  }

  // 고른 후보는 아직 저장하지 않는다. 편집 화면을 나갈 때 내 시간표로 저장한다
  const pick = (index: number) => {
    const c = prep.candidates[index]
    setPickError(null)
    // 같은 분반 구성의 시간표가 이미 있으면 편집 화면이 그것을 연다
    if (drafts.length >= MAX_DRAFTS && !drafts.some((d) => sameSections(d.courses, c.courses))) {
      setPickError(`시간표는 ${MAX_DRAFTS}개까지 만들 수 있어요. 안 쓰는 시간표를 지워 주세요.`)
      return
    }
    writeNewTimetable({
      candidate: index + 1,
      sections: c.courses.map((x) => ({
        courseCodeId: x.courseCodeId,
        division: x.division,
        practiceDivision: x.practiceDivision,
        source: x.source,
      })),
    })
    router.push(NEW_TIMETABLE_HREF)
  }

  return (
    <div className="mt-6 flex flex-col gap-6">
      {drafts.length > 0 && (
        <section aria-label="내 시간표" className="rounded-[14px] border border-navy/25 bg-[#f2f6fb] px-5 py-4">
          <p className="text-[14px] font-semibold text-navy">
            내 시간표 <span className="font-normal text-muted">{drafts.length} / {MAX_DRAFTS}</span>
          </p>
          <ul className="mt-2 flex flex-col divide-y divide-navy/10">
            {drafts.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center gap-x-3 gap-y-2 py-2.5">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[14px] font-semibold text-ink">
                    {draftLabel(d.name)}
                    {d.confirmed && (
                      <span className="ml-2 rounded-full bg-navy px-2 py-0.5 text-[11px] font-semibold text-white">
                        배분으로 넘김
                      </span>
                    )}
                  </p>
                  <p className="text-[12px] text-muted">
                    {d.courses.length}과목 {d.credits}학점
                  </p>
                </div>
                <div className="flex items-center gap-1.5">
                  {d.confirmed && (
                    <Link
                      href={mileageHref(d.id)}
                      className="inline-flex h-9 items-center rounded-full border border-navy/40 px-4 text-[13px] font-semibold text-navy hover:bg-white"
                    >
                      마일리지
                    </Link>
                  )}
                  <Link
                    href={editHref(d.id)}
                    className="inline-flex h-9 items-center rounded-full bg-navy px-4 text-[13px] font-semibold text-white hover:bg-[#002a5a]"
                  >
                    고치기
                  </Link>
                  <button
                    type="button"
                    aria-label={`${d.name} 지우기`}
                    onClick={() => {
                      if (!window.confirm(`‘${d.name}’ 시간표를 지울까요? 저장한 마일리지도 함께 지워져요.`)) return
                      deleteDraft({ variables: { id: d.id } }).catch((e) => setPickError(errorMessage(e)))
                    }}
                    className="flex size-9 items-center justify-center rounded-full text-[18px] text-[#a0a8b6] hover:bg-[#fde8e7] hover:text-[#b42318]"
                  >
                    ×
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
      {pickError && (
        <p role="alert" className="text-[14px] text-[#c2410c]">
          {pickError}
        </p>
      )}
      {prep.problems.length > 0 && (
        <ul className="flex flex-col gap-2 rounded-[12px] border border-[#f3c19c] bg-[#fff7f3] p-4">
          {prep.problems.map((p) => (
            <li key={p} className="text-[14px] text-[#9a3f0c]">
              {p}{' '}
              <Link href={COURSES_HREF} className="font-semibold underline">
                과목 고치기
              </Link>
            </li>
          ))}
        </ul>
      )}

      {prep.searchReason && (
        <p className="rounded-[12px] border border-[#f3c19c] bg-[#fff7f3] p-4 text-[14px] text-[#9a3f0c]">
          {prep.searchReason}
        </p>
      )}

      {prep.candidates.length > 0 ? (
        <TimetableCandidates
          candidates={prep.candidates}
          onPick={pick}
          initial={
            drafts[0]?.candidate && drafts[0].candidate <= prep.candidates.length
              ? drafts[0].candidate - 1
              : 0
          }
        />
      ) : (
        !prep.problems.length && (
          <p className="py-10 text-center text-[15px] text-muted">
            조건에 맞는 시간표를 찾지 못했어요. 조건을 조금 풀어 보세요.
          </p>
        )
      )}

      {prep.notices.map((n) => (
        <p key={n} className="rounded-[12px] bg-[#f5f7fa] p-4 text-[13px] leading-[1.7] text-muted">
          {n}
        </p>
      ))}

      <div className="flex items-center gap-3 border-t border-line pt-6">{back}</div>

      {process.env.NODE_ENV === 'development' && (
        <details className="rounded-[12px] border border-line">
          <summary className="cursor-pointer px-4 py-3 text-[13px] font-semibold text-muted">
            엔진에 넘긴 입력 보기 (개발용)
          </summary>
          <pre className="max-h-[420px] overflow-auto border-t border-line bg-[#f9fafb] p-4 text-[12px] leading-[1.6] text-ink">
            {JSON.stringify(prep.request, null, 2)}
          </pre>
        </details>
      )}
    </div>
  )
}
