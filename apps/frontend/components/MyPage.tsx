'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useRef, useState } from 'react'
import type { TimetableDraftsQuery } from '@/__generated__/graphql'
import { DeleteAccount } from '@/components/DeleteAccount'
import { NameField } from '@/components/TimetableEditor'
import { colorMap, WeekGrid } from '@/components/timetable/shared'
import { ME } from '@/graphql/client/auth/queries'
import { DELETE_TIMETABLE_DRAFT, SAVE_TIMETABLE_DRAFT } from '@/graphql/client/timetable/mutations'
import { TIMETABLE_DRAFTS } from '@/graphql/client/timetable/queries'
import { errorMessage } from '@/libs/graphqlError'
import {
  editHref,
  LOGIN_HREF,
  MY_HREF,
  mileageHref,
  PROFILE_HREF,
  RESULTS_HREF,
} from '@/libs/routes'

type Draft = TimetableDraftsQuery['timetableDrafts'][number]

// 한 학기에 만들 수 있는 시간표 수 (apps/backend/apps/client/timetable/draft.py 의 MAX_TIMETABLES)
const MAX_DRAFTS = 5

/** 마이 페이지: 내 정보와 이번 학기에 저장한 시간표. 시간표마다 고치기, 마일리지 배분, 지우기. */
export function MyPage() {
  const router = useRouter()
  const me = useQuery(ME)
  const user = me.data?.me
  const loggedOut = !me.loading && !user
  const list = useQuery(TIMETABLE_DRAFTS, user ? { fetchPolicy: 'network-only' } : skipToken)
  const [error, setError] = useState<string | null>(null)
  // 탈퇴한 뒤에는 로그인 화면이 아니라 첫 화면으로 간다 (DeleteAccount)
  const deleted = useRef(false)

  useEffect(() => {
    if (loggedOut && !deleted.current) router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(MY_HREF)}`)
  }, [loggedOut, router])

  if (!user) return <p className="mt-8 text-[14px] text-muted">불러오는 중이에요.</p>
  const drafts = list.data?.timetableDrafts
  const profile = user.profile

  return (
    <div className="mt-6 flex flex-col gap-8">
      <section
        aria-label="내 정보"
        className="flex flex-wrap items-center justify-between gap-4 rounded-[16px] border border-line bg-white px-6 py-5"
      >
        <div>
          <p className="text-[18px] font-bold text-ink">{user.email.split('@')[0]}</p>
          <p className="mt-0.5 text-[13px] text-muted">
            {user.email}
            {profile &&
              ` · ${profile.department.name} · ${String(profile.admissionYear % 100).padStart(2, '0')}학번 · ${profile.grade}학년 · 마일리지 ${profile.mileageBudget}점`}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={PROFILE_HREF}
            className="inline-flex h-10 items-center rounded-full border border-[#d9dfe8] px-5 text-[14px] text-ink hover:border-navy"
          >
            프로필 고치기
          </Link>
          <DeleteAccount
            email={user.email}
            onDeleted={() => {
              deleted.current = true
            }}
          />
        </div>
      </section>

      <section aria-label="내 시간표">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 className="text-[20px] font-bold text-ink">
            내 시간표{' '}
            {drafts && (
              <span className="text-[15px] font-semibold text-muted">
                {drafts.length} / {MAX_DRAFTS}
              </span>
            )}
          </h2>
          {drafts && drafts.length < MAX_DRAFTS && (
            <Link
              href={RESULTS_HREF}
              className="inline-flex h-10 items-center rounded-full bg-navy px-5 text-[14px] font-semibold text-white hover:bg-[#002a5a]"
            >
              + 후보에서 새로 만들기
            </Link>
          )}
        </div>
        {(list.error || error) && (
          <p role="alert" className="mt-3 text-[14px] text-[#c2410c]">
            {list.error ? errorMessage(list.error) : error}
          </p>
        )}

        {!drafts ? (
          <p className="mt-6 text-[14px] text-muted">불러오는 중이에요.</p>
        ) : drafts.length === 0 ? (
          <div className="mt-4 flex flex-col items-start gap-3 rounded-[16px] border border-dashed border-line p-8">
            <p className="text-[15px] text-muted">아직 저장한 시간표가 없어요. 후보를 보고 마음에 드는 안을 골라 보세요.</p>
            <Link
              href={RESULTS_HREF}
              className="inline-flex h-11 items-center rounded-full bg-navy px-6 text-[15px] font-semibold text-white"
            >
              시간표 후보 보기
            </Link>
          </div>
        ) : (
          <ul className="mt-4 grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
            {drafts.map((d) => (
              <DraftCard
                key={d.id}
                draft={d}
                budget={profile?.mileageBudget ?? null}
                onError={setError}
              />
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

function DraftCard({
  draft,
  budget,
  onError,
}: {
  draft: Draft
  budget: number | null
  onError: (message: string | null) => void
}) {
  const router = useRouter()
  const [confirm, { loading: confirming }] = useMutation(SAVE_TIMETABLE_DRAFT)
  const [remove, { loading: removing }] = useMutation(DELETE_TIMETABLE_DRAFT, {
    refetchQueries: ['TimetableDrafts'],
  })
  const empty = draft.courses.length === 0

  // 아직 넘기지 않은 시간표는 그대로 확정한 뒤 마일리지 화면으로 간다
  const toMileage = () => {
    onError(null)
    if (draft.confirmed) return router.push(mileageHref(draft.id))
    confirm({
      variables: {
        id: draft.id,
        confirm: true,
        sections: draft.courses.map((c) => ({
          courseCodeId: c.courseCodeId,
          division: c.division,
          practiceDivision: c.practiceDivision,
          source: c.source,
        })),
      },
    })
      .then(() => router.push(mileageHref(draft.id)))
      .catch((e) => onError(errorMessage(e)))
  }

  return (
    <li className="flex flex-col gap-3 rounded-[16px] border border-line bg-white p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <NameField id={draft.id} name={draft.name} />
          <p className="mt-0.5 text-[13px] text-muted">
            {draft.courses.length}과목 {draft.credits}학점
            {draft.savedMileage != null &&
              ` · 마일리지 ${draft.savedMileage}${budget ? ` / ${budget}` : ''}점 저장`}
          </p>
        </div>
        <span
          className={`shrink-0 rounded-full px-2.5 py-1 text-[12px] font-semibold ${
            draft.savedMileage != null
              ? 'bg-[#dcf1df] text-[#0d5418]'
              : draft.confirmed
                ? 'bg-navy text-white'
                : 'bg-[#f1f4f8] text-muted'
          }`}
        >
          {draft.savedMileage != null ? '배분 완료' : draft.confirmed ? '배분 중' : '고치는 중'}
        </span>
      </div>

      {empty ? (
        <p className="rounded-[10px] bg-[#f5f7fa] py-10 text-center text-[13px] text-muted">과목이 없어요.</p>
      ) : (
        <Link href={editHref(draft.id)} aria-label={`${draft.name} 고치기`} className="block rounded-[10px] hover:bg-[#fafbfc]">
          <WeekGrid
            courses={draft.courses}
            color={colorMap(draft.courses)}
            rowHeight="1.05rem"
            render={(c) => <span className="block truncate text-[10px] font-semibold sm:text-[11px]">{c.title}</span>}
          />
        </Link>
      )}

      <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
        <Link
          href={editHref(draft.id)}
          className="inline-flex h-9 items-center rounded-full border border-[#d9dfe8] px-4 text-[13px] font-semibold text-ink hover:border-navy"
        >
          고치기
        </Link>
        <button
          type="button"
          disabled={empty || confirming}
          onClick={toMileage}
          className="h-9 rounded-full bg-navy px-4 text-[13px] font-semibold text-white hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd]"
        >
          {confirming ? '넘어가는 중' : draft.savedMileage != null ? '마일리지 다시 보기' : '마일리지 배분하기'}
        </button>
        <button
          type="button"
          disabled={removing}
          onClick={() => {
            if (!window.confirm(`‘${draft.name}’ 시간표를 지울까요? 저장한 마일리지도 함께 지워져요.`)) return
            onError(null)
            remove({ variables: { id: draft.id } }).catch((e) => onError(errorMessage(e)))
          }}
          className="ml-auto h-9 rounded-full px-3 text-[13px] text-muted hover:bg-[#fde8e7] hover:text-[#b42318]"
        >
          지우기
        </button>
      </div>
    </li>
  )
}
