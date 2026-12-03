'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useRef, useState } from 'react'
import { TimetableCandidates } from '@/components/TimetableCandidates'
import { ME } from '@/graphql/client/auth/queries'
import { PREPARE_TIMETABLE, SAVE_TIMETABLE_DRAFT } from '@/graphql/client/timetable/mutations'
import { TIMETABLE_DRAFT } from '@/graphql/client/timetable/queries'
import { errorMessage } from '@/libs/graphqlError'
import { COURSES_HREF, EDIT_HREF, LOGIN_HREF, PRIORITIES_HREF, RESULTS_HREF } from '@/libs/routes'

/** 저장한 1~4단계로 시간표 후보를 만들어 크게 보여 준다. */
export function TimetableResults() {
  const router = useRouter()
  const me = useQuery(ME)
  const loggedOut = !me.loading && !me.data?.me
  const [prepare, { data, loading, error, called }] = useMutation(PREPARE_TIMETABLE)
  const started = useRef(false)
  const draftQuery = useQuery(
    TIMETABLE_DRAFT,
    me.data?.me ? { fetchPolicy: 'network-only' } : skipToken,
  )
  const draft = draftQuery.data?.timetableDraft
  const hasDraft = !!draft?.exists && draft.courses.length > 0
  const [saveDraft, { loading: picking }] = useMutation(SAVE_TIMETABLE_DRAFT, {
    refetchQueries: ['TimetableDraft'],
  })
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

  const pick = (index: number) => {
    const c = prep.candidates[index]
    if (
      hasDraft &&
      !window.confirm(
        `고치던 시간표가 있어요. 그 시간표 대신 ${index + 1}안으로 새로 고칠까요?`,
      )
    )
      return
    setPickError(null)
    saveDraft({
      variables: {
        candidate: index + 1,
        sections: c.courses.map((x) => ({
          courseCodeId: x.courseCodeId,
          division: x.division,
          source: x.source,
        })),
      },
    })
      .then(() => router.push(EDIT_HREF))
      .catch((e) => setPickError(errorMessage(e)))
  }

  return (
    <div className="mt-6 flex flex-col gap-6">
      {hasDraft && draft && (
        <div className="flex flex-col gap-3 rounded-[14px] border border-navy/25 bg-[#f2f6fb] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[14px] text-ink">
            <strong className="font-semibold text-navy">
              {draft.confirmed ? '마일리지 배분으로 넘긴 시간표가 있어요.' : '고치던 시간표가 있어요.'}
            </strong>{' '}
            {draft.candidate ? `${draft.candidate}안에서 시작, ` : ''}
            {draft.courses.length}과목 {draft.credits}학점
          </p>
          <Link
            href={EDIT_HREF}
            className="inline-flex h-10 shrink-0 items-center justify-center rounded-full bg-navy px-5 text-[14px] font-semibold text-white hover:bg-[#002a5a]"
          >
            이어서 고치기
          </Link>
        </div>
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
          picking={picking}
          initial={
            draft?.candidate && draft.candidate <= prep.candidates.length ? draft.candidate - 1 : 0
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
