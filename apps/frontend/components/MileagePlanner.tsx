'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useRef, useState } from 'react'
import type { MileagePlanQuery } from '@/__generated__/graphql'
import { draftLabel, SourceBadge, slotText, WeekGrid } from '@/components/timetable/shared'
import { ME } from '@/graphql/client/auth/queries'
import { SAVE_MILEAGE } from '@/graphql/client/mileage/mutations'
import { MILEAGE_HISTORY, MILEAGE_PLAN } from '@/graphql/client/mileage/queries'
import { TIMETABLE_DRAFTS } from '@/graphql/client/timetable/queries'
import { errorMessage } from '@/libs/graphqlError'
import { editHref, LOGIN_HREF, MILEAGE_HREF, mileageHref, RESULTS_HREF } from '@/libs/routes'

type Plan = MileagePlanQuery['mileagePlan']
type Course = Plan['courses'][number]

const keyOf = (c: { courseCodeId: number; division: number; practiceDivision: number }) =>
  `${c.courseCodeId}-${c.division}-${c.practiceDivision}`
/** m 점을 걸 때 합격 확률. 0 점은 신청하지 않음 */
const chance = (c: Course, m: number) => (m > 0 ? (c.curve[Math.min(m, c.curve.length) - 1] ?? 0) : 0)
const pct = (p: number) => `${Math.round(p * 100)}%`
/** 공식 마일리지 기록이 없어 예측하지 않은 과목. 자동 배분에서 빠지고 직접 점수를 넣는다 */
const manual = (c: Course) => c.record !== 'predicted'
const RECORD_TEXT: Record<string, string> = {
  no_record: '공식 마일리지 신청 기록을 찾지 못했어요!',
  new: '새로 개설된 분반이에요!',
}

/** 6단계: 확정한 시간표(id)의 과목에 마일리지를 나눈다. 추천에서 시작해 직접 고칠 수 있다.
 * id 가 없으면 가장 최근에 확정한 시간표로 간다. */
export function MileagePlanner({ id }: { id: number | null }) {
  const router = useRouter()
  const me = useQuery(ME)
  const loggedOut = !me.loading && !me.data?.me
  const list = useQuery(TIMETABLE_DRAFTS, me.data?.me ? { fetchPolicy: 'network-only' } : skipToken)
  const drafts = list.data?.timetableDrafts
  const ready = drafts?.filter((d) => d.confirmed && d.courses.length > 0) ?? []
  const current = drafts?.find((d) => d.id === id)
  const confirmed = !!current?.confirmed && current.courses.length > 0
  const plan = useQuery(
    MILEAGE_PLAN,
    id && confirmed ? { variables: { timetableId: id }, fetchPolicy: 'network-only' } : skipToken,
  )
  const fallback = !id && ready[0] ? ready[0].id : null

  useEffect(() => {
    if (loggedOut) router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(MILEAGE_HREF)}`)
  }, [loggedOut, router])
  useEffect(() => {
    if (fallback) router.replace(mileageHref(fallback))
  }, [fallback, router])

  const error = list.error ?? plan.error
  if (error) return <p className="mt-8 text-[14px] text-[#c2410c]">{errorMessage(error)}</p>
  if (!drafts || fallback) return <p className="mt-8 text-[14px] text-muted">불러오는 중이에요.</p>
  if (!confirmed) {
    return (
      <div className="mt-10 flex flex-col items-start gap-4">
        <p className="text-[15px] text-muted">
          {id && !current
            ? '시간표를 찾을 수 없어요.'
            : '먼저 시간표를 골라 고친 뒤 ‘이 시간표로 마일리지 배분하기’를 눌러 주세요.'}
        </p>
        <Link
          href={current ? editHref(current.id) : RESULTS_HREF}
          className="inline-flex h-11 items-center rounded-full bg-navy px-6 text-[15px] font-semibold text-white"
        >
          {current ? '시간표 고치러 가기' : '내 시간표와 후보 보러 가기'}
        </Link>
      </div>
    )
  }
  return (
    <>
      {ready.length > 1 && (
        <nav aria-label="배분할 시간표" className="mt-4 flex flex-wrap gap-2">
          {ready.map((d) => (
            <Link
              key={d.id}
              href={mileageHref(d.id)}
              aria-current={d.id === id ? 'page' : undefined}
              className={`rounded-full px-4 py-2 text-[13px] font-semibold ${
                d.id === id ? 'bg-navy text-white' : 'bg-[#eef1f5] text-ink hover:bg-[#e2e8f0]'
              }`}
            >
              {draftLabel(d.name)} · {d.credits}학점
            </Link>
          ))}
        </nav>
      )}
      {plan.data && id ? (
        <Planner key={id} timetableId={id} plan={plan.data.mileagePlan} />
      ) : (
        <div className="mt-16 flex flex-col items-center gap-4 py-16" aria-live="polite">
          <span className="size-10 animate-spin rounded-full border-4 border-[#e8eef7] border-t-navy" />
          <p className="text-[15px] text-muted">지난 학기 기록으로 합격 확률을 계산하는 중이에요.</p>
          <p className="text-[13px] text-[#a0a8b6]">서버를 막 켰다면 처음 한 번은 20초쯤 걸려요.</p>
        </div>
      )}
    </>
  )
}

// 합격 확률 구간 → 시간표 칸 색. 색만으로 읽지 않게 칸에 % 숫자도 쓴다
const BANDS = [
  { min: 0.8, label: '안정 80% 이상', cls: 'bg-[#dcf1df] text-[#0d5418] border-[#008a17]', dot: '#008a17', ink: '#0d6b1c' },
  { min: 0.5, label: '애매 50~80%', cls: 'bg-[#fdf1d2] text-[#6b5200] border-[#f2a600]', dot: '#f2a600', ink: '#8a5a00' },
  { min: 0.0001, label: '위험 50% 미만', cls: 'bg-[#fde3e3] text-[#8f1c1d] border-[#ec4647]', dot: '#ec4647', ink: '#b42318' },
]
const NONE = { label: '신청 안 함 (0점)', cls: 'bg-[#f1f4f8] text-[#5b6474] border-[#a0a8b6]', dot: '#a0a8b6', ink: '#5b6474' }
const MANUAL = { label: '예측 없음 (직접 입력)', cls: 'bg-white text-ink border-[#a0a8b6] border-dashed', dot: '#ffffff', ink: '#5b6474' }
const bandOf = (p: number) => BANDS.find((b) => p >= b.min) ?? NONE
const bandOfCourse = (c: Course, m: number) => (manual(c) && m > 0 ? MANUAL : bandOf(chance(c, m)))

function Planner({ timetableId, plan }: { timetableId: number; plan: Plan }) {
  const initial = () =>
    Object.fromEntries(plan.courses.map((c) => [keyOf(c), c.saved ?? c.recommended]))
  const [bids, setBids] = useState<Record<string, number>>(initial)
  const [savedBids, setSavedBids] = useState<Record<string, number> | null>(
    plan.courses.every((c) => c.saved != null) ? initial() : null,
  )
  const [selected, setSelected] = useState(plan.courses[0] ? keyOf(plan.courses[0]) : '')
  const [save, { loading: saving }] = useMutation(SAVE_MILEAGE)
  const [serverError, setServerError] = useState<string | null>(null)

  const bid = (c: Course) => bids[keyOf(c)] ?? 0
  const used = plan.courses.reduce((s, c) => s + bid(c), 0)
  const left = plan.budget - used
  const maxCount = plan.courses.filter((c) => bid(c) >= plan.maxPerCourse).length
  const problems = [
    left < 0 && `${-left}점 넘었어요. 모두 합쳐 ${plan.budget}점까지예요.`,
    maxCount > 1 && `${plan.maxPerCourse}점은 한 과목에만 걸 수 있어요.`,
    serverError,
  ].filter((x): x is string => !!x)
  const expected = plan.courses.reduce((s, c) => s + chance(c, bid(c)), 0)
  const predicted = plan.courses.filter((c) => !manual(c)).length
  const hasManual = predicted < plan.courses.length
  const isRecommended = plan.courses.every((c) => bid(c) === c.recommended)
  const dirty = !savedBids || plan.courses.some((c) => savedBids[keyOf(c)] !== bid(c))

  const set = (c: Course, m: number) => {
    setServerError(null)
    setBids((b) => ({ ...b, [keyOf(c)]: Math.max(0, Math.min(c.cap, Math.round(m))) }))
  }
  const current = plan.courses.find((c) => keyOf(c) === selected) ?? plan.courses[0]
  const color = new Map(plan.courses.map((c) => [c.courseCodeId, bandOfCourse(c, bid(c)).cls]))

  return (
    <div className="mt-4 flex flex-col gap-3">
      <section
        aria-label="마일리지 요약"
        className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-[16px] border border-line bg-white px-5 py-3"
      >
        <div className="min-w-[220px] flex-1">
          <p className="flex items-baseline gap-2 text-[13px] text-muted">
            쓴 마일리지
            <span className="text-[20px] font-bold tabular-nums text-ink">
              <span className={left < 0 ? 'text-[#c2410c]' : ''}>{used}</span>
              <span className="text-[14px] font-semibold text-muted"> / {plan.budget}</span>
            </span>
            <span className={`text-[13px] font-semibold ${left < 0 ? 'text-[#c2410c]' : 'text-navy'}`}>
              {left >= 0 ? `${left}점 남음` : `${-left}점 넘음`}
            </span>
          </p>
          <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-[#eef1f5]">
            <div
              className={`h-full rounded-full ${left < 0 ? 'bg-[#c2410c]' : 'bg-navy'}`}
              style={{ width: `${Math.min(100, (used / plan.budget) * 100)}%` }}
            />
          </div>
        </div>
        <p className="text-[13px] text-muted">
          붙을 것으로 보는 과목{' '}
          <strong className="text-[20px] font-bold tabular-nums text-ink">{expected.toFixed(1)}</strong>
          <span className="tabular-nums"> / {predicted}</span>
          {hasManual && <span> (직접 입력 {plan.courses.length - predicted}과목 제외)</span>}
        </p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={isRecommended}
            onClick={() => {
              setServerError(null)
              setBids(Object.fromEntries(plan.courses.map((c) => [keyOf(c), c.recommended])))
            }}
            className="h-9 rounded-full border border-[#d9dfe8] px-4 text-[13px] text-ink hover:border-navy disabled:cursor-not-allowed disabled:opacity-40"
          >
            추천대로
          </button>
          <button
            type="button"
            disabled={saving || problems.length > 0 || !dirty}
            onClick={() => {
              save({
                variables: {
                  timetableId,
                  bids: plan.courses.map((c) => ({
                    courseCodeId: c.courseCodeId,
                    division: c.division,
                    practiceDivision: c.practiceDivision,
                    mileage: bid(c),
                  })),
                },
              })
                .then(() => setSavedBids(bids))
                .catch((e) => setServerError(errorMessage(e)))
            }}
            className="h-9 rounded-full bg-navy px-5 text-[13px] font-semibold text-white hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd]"
          >
            {saving ? '저장하는 중' : dirty ? '저장하기' : '저장됨'}
          </button>
        </div>
        {problems.length > 0 && (
          <div className="basis-full">
            {problems.map((p) => (
              <p key={p} role="alert" className="text-[13px] text-[#c2410c]">
                {p}
              </p>
            ))}
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1fr)_320px]">
        <section aria-label="시간표" className="rounded-[16px] border border-line bg-white p-3 sm:p-4">
          <div className="mb-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-muted">
            {[...BANDS, NONE, ...(hasManual ? [MANUAL] : [])].map((b) => (
              <span key={b.label} className="flex items-center gap-1.5">
                <span
                  aria-hidden
                  className={`size-2.5 rounded-full ${b === MANUAL ? 'border border-dashed border-[#a0a8b6]' : ''}`}
                  style={{ background: b.dot }}
                />
                {b.label}
              </span>
            ))}
            <span className="ml-auto hidden sm:inline">칸을 누르면 오른쪽에서 고쳐요</span>
          </div>
          <WeekGrid
            courses={plan.courses}
            color={color}
            rowHeight="2.6rem"
            selected={current?.courseCodeId}
            onSelect={(c) => setSelected(keyOf(c))}
            renderOnline={(c) => {
              const m = bid(c)
              return (
                <span className="flex items-baseline gap-2">
                  <span>{c.title}</span>
                  <span className="font-normal tabular-nums opacity-80">{m}점</span>
                  <span className="font-bold tabular-nums">{m > 0 && !manual(c) ? pct(chance(c, m)) : '–'}</span>
                </span>
              )
            }}
            render={(c, length) => {
              const m = bid(c)
              return (
                <span className="flex h-full flex-col">
                  <span className={`${length > 1 ? 'line-clamp-2' : 'truncate'} font-semibold`}>{c.title}</span>
                  <span className="mt-auto flex items-baseline justify-end gap-1 tabular-nums sm:justify-between">
                    <span className="hidden opacity-80 sm:inline">{m}점</span>
                    <span className={`font-bold ${length > 1 ? 'text-[13px] sm:text-[20px]' : 'text-[12px] sm:text-[13px]'}`}>
                      {m > 0 ? (manual(c) ? `${m}점` : pct(chance(c, m))) : '–'}
                    </span>
                  </span>
                </span>
              )
            }}
          />
        </section>

        {current && (
          <Editor
            key={keyOf(current)}
            course={current}
            semester={plan.semester}
            mileage={bid(current)}
            left={left}
            onChange={(m) => set(current, m)}
          />
        )}
      </div>

      <p className="text-[12px] leading-[1.6] text-muted">
        지난 6학기 마일리지 기록으로 학습한 모델이 계산했어요.
        {plan.standardUsed.length > 0 &&
          ` ${plan.standardUsed.join(', ')}을 몰라 보통 학생 값으로 계산했어요.`}{' '}
        <Link href={editHref(timetableId)} className="underline hover:text-navy">
          시간표 고치기
        </Link>
      </p>
    </div>
  )
}

/** 고른 과목의 마일리지를 고친다: −/+, 빠른 버튼, 확률 곡선 누르기. */
function Editor({
  course,
  semester,
  mileage,
  left,
  onChange,
}: {
  course: Course
  semester: string
  mileage: number
  left: number
  onChange: (m: number) => void
}) {
  const p = chance(course, mileage)
  const band = bandOfCourse(course, mileage)
  const rec = course.recommended
  const noCurve = manual(course)
  // 남은 점수를 모두 이 과목에
  const all = Math.min(course.cap, mileage + Math.max(0, left))
  const quick = [
    { label: '0점 (신청 안 함)', m: 0 },
    ...(noCurve ? [] : [{ label: `추천 ${rec}점`, m: rec }]),
    { label: '남은 점수 모두', m: all },
  ]
  return (
    <section
      aria-label={`${course.title} 마일리지 고치기`}
      className="flex flex-col gap-3 rounded-[16px] border border-line bg-white p-4"
    >
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <p className="text-[16px] font-bold leading-snug text-ink">{course.title}</p>
          <p className="mt-0.5 text-[12px] text-muted">
            {course.division}분반{course.practiceDivision ? ` 실습 ${course.practiceDivision}` : ''} · {course.credits}학점 · {slotText(course.times)}
            {course.isInMajor && ' · 전공자'}
            {!course.isFirst && ' · 재수강'}
          </p>
        </div>
        <SourceBadge source={course.source} />
      </div>
      {noCurve ? (
        <p className="rounded-[10px] bg-[#f5f7fa] px-3 py-2 text-[13px] font-semibold text-ink">
          {RECORD_TEXT[course.record]}
        </p>
      ) : (
        course.basedOn &&
        course.basedOn !== semester && <BasedOn basedOn={course.basedOn} />
      )}

      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-1.5">
          <Step label="1점 빼기" onClick={() => onChange(mileage - 1)} disabled={mileage <= 0}>
            −
          </Step>
          <input
            type="number"
            inputMode="numeric"
            min={0}
            max={course.cap}
            value={mileage}
            aria-label={`${course.title} 마일리지`}
            onChange={(e) => onChange(Number(e.target.value) || 0)}
            className="h-11 w-16 rounded-[10px] border border-line text-center text-[20px] font-bold tabular-nums text-ink focus:border-navy [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none"
          />
          <Step label="1점 더하기" onClick={() => onChange(mileage + 1)} disabled={mileage >= course.cap}>
            +
          </Step>
          <span className="ml-1 text-[13px] text-muted">점</span>
        </div>
        <div className="text-right">
          <p className="text-[32px] font-bold leading-none tabular-nums" style={{ color: band.ink }}>
            {mileage > 0 && !noCurve ? pct(p) : '–'}
          </p>
          <p className="mt-1 text-[11px] text-muted">{noCurve ? '예측 없음' : band.label.split(' ')[0]}</p>
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {quick.map((q) => (
          <button
            key={q.label}
            type="button"
            disabled={q.m === mileage}
            onClick={() => onChange(q.m)}
            className="h-8 rounded-full border border-[#d9dfe8] px-3 text-[12px] text-ink hover:border-navy disabled:cursor-default disabled:border-navy disabled:bg-[#f2f6fb] disabled:text-navy"
          >
            {q.label}
          </button>
        ))}
      </div>

      {noCurve ? (
        <p className="text-[11px] leading-[1.5] text-muted">
          합격 확률을 계산할 기록이 없어 자동 배분에서 빼고 0점으로 두었어요. 직접 점수를 넣어 주세요. 이 과목엔 최대{' '}
          {course.cap}점까지 걸 수 있어요.
        </p>
      ) : (
        <>
          <Curve course={course} mileage={mileage} onPick={onChange} />
          <p className="text-[11px] leading-[1.5] text-muted">
            곡선을 누르면 그 점수로 바뀌어요. 점선은 추천 점수{rec > 0 ? ` (${rec}점, ${pct(chance(course, rec))})` : ''},
            이 과목엔 최대 {course.cap}점까지 걸 수 있어요.
          </p>
          <History course={course} />
        </>
      )}
    </section>
  )
}

/** "마일리지 기록 보기" 버튼. 누르면 이 분반의 지난 학기 공식 마일리지 신청 기록을 다이얼로그로 보여 준다 */
function History({ course }: { course: Course }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="h-9 rounded-full border border-[#d9dfe8] text-[13px] font-semibold text-ink hover:border-navy hover:text-navy"
      >
        마일리지 기록 보기
      </button>
      {open && <HistoryDialog course={course} onClose={() => setOpen(false)} />}
    </>
  )
}

const ratio = (x: number) => String(Number(x.toFixed(4)))
const yes = (v: boolean) => (v ? 'O' : '–')

function HistoryDialog({ course, onClose }: { course: Course; onClose: () => void }) {
  const { data, loading, error } = useQuery(MILEAGE_HISTORY, {
    variables: { courseCodeId: course.courseCodeId, division: course.division },
  })
  const rows = data?.mileageHistory
  const [index, setIndex] = useState(0)
  const r = rows?.[index]
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', onKey)
    return () => {
      document.body.style.overflow = overflow
      window.removeEventListener('keydown', onKey)
    }
  }, [onClose])

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-3 sm:p-6"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={`${course.title} 마일리지 기록`}
        className="flex max-h-[88vh] w-full max-w-4xl flex-col rounded-[16px] bg-white shadow-xl"
      >
        <div className="flex items-start gap-3 border-b border-line px-5 py-4">
          <div className="min-w-0 flex-1">
            <p className="text-[17px] font-bold text-ink">{course.title} 마일리지 기록</p>
            <p className="mt-0.5 text-[12px] text-muted">
              {course.division}분반 · 공식 마일리지 신청 결과 (같은 분반 번호라도 학기마다 교수가 다를 수 있어요)
            </p>
          </div>
          <button
            type="button"
            aria-label="닫기"
            onClick={onClose}
            className="flex size-9 shrink-0 items-center justify-center rounded-full text-[20px] text-muted hover:bg-[#f1f4f8] hover:text-ink"
          >
            ×
          </button>
        </div>

        {error ? (
          <p className="px-5 py-6 text-[13px] text-[#c2410c]">{errorMessage(error)}</p>
        ) : loading || !rows ? (
          <p className="px-5 py-6 text-[13px] text-muted">불러오는 중이에요.</p>
        ) : !r ? (
          <p className="px-5 py-6 text-[13px] text-muted">이 분반의 공식 마일리지 기록이 없어요.</p>
        ) : (
          <>
            <div className="flex flex-wrap gap-1.5 px-5 pt-3">
              {rows.map((x, i) => (
                <button
                  key={`${x.semester}-${x.practiceDivision}`}
                  type="button"
                  aria-pressed={i === index}
                  onClick={() => setIndex(i)}
                  className={`rounded-full px-3 py-1.5 text-[12px] font-semibold ${
                    i === index ? 'bg-navy text-white' : 'bg-[#eef1f5] text-ink hover:bg-[#e2e8f0]'
                  }`}
                >
                  {x.semester}
                  {x.practiceDivision > 0 && ` 실습 ${x.practiceDivision}`}
                </button>
              ))}
            </div>
            <p className="px-5 pt-3 text-[13px] text-ink">
              {r.professors.length > 0 ? r.professors.join(', ') : '교수 정보 없음'} · 정원 {r.capacity}명
              {r.majorQuota != null && ` (전공자 ${r.majorQuota}명)`} · 상한 {r.maxMileage}점 · 신청 {r.bids.length}명
            </p>
            <div className="mt-2 min-h-0 flex-1 overflow-auto px-5 pb-4">
              <table className="w-full min-w-[640px] text-[12px] tabular-nums">
                <thead className="sticky top-0 bg-white">
                  <tr className="border-b border-line text-muted">
                    <th className="py-1.5 text-right font-normal">순서</th>
                    <th className="py-1.5 text-right font-normal">마일리지</th>
                    <th className="py-1.5 text-center font-normal">합격</th>
                    <th className="py-1.5 text-right font-normal">학년</th>
                    <th className="py-1.5 text-center font-normal">전공자</th>
                    <th className="py-1.5 text-right font-normal">신청 과목 수</th>
                    <th className="py-1.5 text-center font-normal">졸업·수료 신청</th>
                    <th className="py-1.5 text-center font-normal">초수강</th>
                    <th className="py-1.5 text-right font-normal">총 이수 비율</th>
                    <th className="py-1.5 pr-1 text-right font-normal">직전 학기 이수 비율</th>
                  </tr>
                </thead>
                <tbody>
                  {r.bids.map((b, i) => (
                    <tr
                      key={i}
                      className={`border-b border-[#eef1f5] ${b.isRegistered ? 'text-ink' : 'bg-[#fafbfc] text-[#a0a8b6]'}`}
                    >
                      <td className="py-1 text-right">{i + 1}</td>
                      <td className="py-1 text-right font-semibold">{b.mileage}</td>
                      <td className={`py-1 text-center font-semibold ${b.isRegistered ? 'text-[#0d6b1c]' : ''}`}>
                        {b.isRegistered ? '합격' : '불합격'}
                      </td>
                      <td className="py-1 text-right">{b.grade}</td>
                      <td className="py-1 text-center">{yes(b.isInMajor)}</td>
                      <td className="py-1 text-right">{b.requested}</td>
                      <td className="py-1 text-center">{yes(b.isGraduate)}</td>
                      <td className="py-1 text-center">{yes(b.isFirst)}</td>
                      <td className="py-1 text-right">{ratio(b.creditCompletionRate)}</td>
                      <td className="py-1 pr-1 text-right">{ratio(b.earnedBefPerAllowed)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {r.bids.length === 0 && <p className="py-4 text-[13px] text-muted">이 학기에 신청한 사람이 없어요.</p>}
            </div>
          </>
        )}
      </div>
    </div>
  )
}

/** "2026-1학기 기록으로 예측했어요!" 와 물음표를 누르면 나오는 설명 */
function BasedOn({ basedOn }: { basedOn: string }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="text-[13px] text-ink">
      <p className="font-semibold">
        {basedOn}학기 기록으로 예측했어요!
        <sup>
          <button
            type="button"
            aria-expanded={open}
            aria-label="왜 이 학기 기록으로 예측했나요?"
            onClick={() => setOpen((o) => !o)}
            className="ml-0.5 inline-flex size-4 items-center justify-center rounded-full border border-[#a0a8b6] text-[10px] font-bold text-muted hover:border-navy hover:text-navy"
          >
            ?
          </button>
        </sup>
      </p>
      {open && (
        <p className="mt-1 rounded-[10px] bg-[#f5f7fa] px-3 py-2 text-[12px] leading-[1.6] text-muted">
          연픽에는 아직 이번 학기 이 분반의 공식 정원 데이터가 없어요. 그래서 이 분반의 공식 정원·상한이 있는 가장
          최근 학기인 {basedOn}학기 정보로 합격 확률을 계산했어요.
        </p>
      )}
    </div>
  )
}

function Step({
  label,
  onClick,
  disabled,
  children,
}: {
  label: string
  onClick: () => void
  disabled: boolean
  children: React.ReactNode
}) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      disabled={disabled}
      className="flex size-11 shrink-0 items-center justify-center rounded-full border border-line text-[20px] text-ink hover:border-navy disabled:opacity-30"
    >
      {children}
    </button>
  )
}

const H = 150
const PAD = { left: 34, right: 8, top: 8, bottom: 20 }
const plotH = H - PAD.top - PAD.bottom

function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [width, setWidth] = useState(280)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)))
    observer.observe(el)
    return () => observer.disconnect()
  }, [])
  return [ref, width] as const
}

/** 마일리지(1~36) → 합격 확률 곡선. 누르면 그 점수로 바꾼다. */
function Curve({ course, mileage, onPick }: { course: Course; mileage: number; onPick: (m: number) => void }) {
  const svg = useRef<SVGSVGElement>(null)
  const [box, W] = useWidth<HTMLDivElement>()
  const plotW = Math.max(10, W - PAD.left - PAD.right)
  const [hover, setHover] = useState<number | null>(null)
  const n = course.curve.length
  const x = (m: number) => PAD.left + ((m - 1) / (n - 1)) * plotW
  const y = (p: number) => PAD.top + (1 - p) * plotH
  const path = course.curve
    .slice(0, course.cap)
    .map((p, i) => `${i ? 'L' : 'M'}${x(i + 1).toFixed(1)},${y(p).toFixed(1)}`)
    .join('')
  const capX = x(course.cap)
  const toM = (clientX: number) => {
    const r = svg.current?.getBoundingClientRect()
    if (!r) return null
    const m = Math.round(((clientX - r.left - PAD.left) / plotW) * (n - 1) + 1)
    return Math.max(1, Math.min(course.cap, m))
  }
  const shown = hover ?? (mileage > 0 ? mileage : null)

  return (
    <div ref={box} className="relative pt-7">
      <svg
        ref={svg}
        width={W}
        height={H}
        className="block cursor-crosshair touch-none select-none"
        role="img"
        aria-label={`${course.title} 합격 확률 곡선. ${mileage}점이면 ${pct(chance(course, mileage))}`}
        onPointerMove={(e) => setHover(toM(e.clientX))}
        onPointerLeave={() => setHover(null)}
        onPointerDown={(e) => {
          const m = toM(e.clientX)
          if (m) onPick(m)
        }}
      >
        {[0.5, 0.8].map((p) => (
          <line
            key={p}
            x1={PAD.left}
            x2={W - PAD.right}
            y1={y(p)}
            y2={y(p)}
            stroke={p === 0.8 ? '#008a17' : '#f2a600'}
            strokeOpacity={0.35}
            strokeWidth={1}
          />
        ))}
        {[0, 0.5, 0.8, 1].map((p) => (
          <text key={p} x={PAD.left - 6} y={y(p) + 3.5} textAnchor="end" fontSize={10} fill="#8a94a6">
            {p * 100}%
          </text>
        ))}
        {[1, 12, 24, 36].filter((m) => m <= n).map((m) => (
          <text key={m} x={x(m)} y={H - 5} textAnchor="middle" fontSize={10} fill="#8a94a6">
            {m}점
          </text>
        ))}
        {course.cap < n && (
          <g>
            <rect x={capX} y={PAD.top} width={W - PAD.right - capX} height={plotH} fill="#f5f7fa" />
            <text x={(capX + W - PAD.right) / 2} y={PAD.top + 14} textAnchor="middle" fontSize={9} fill="#8a94a6">
              걸 수 없음
            </text>
          </g>
        )}
        {course.recommended > 0 && (
          <line
            x1={x(course.recommended)}
            x2={x(course.recommended)}
            y1={PAD.top}
            y2={PAD.top + plotH}
            stroke="#8a94a6"
            strokeWidth={1}
            strokeDasharray="3 3"
          />
        )}
        {hover != null && (
          <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + plotH} stroke="#c5cfdd" strokeWidth={1} />
        )}
        <path d={path} fill="none" stroke="#003876" strokeWidth={2} strokeLinejoin="round" />
        {mileage > 0 && (
          <circle
            cx={x(mileage)}
            cy={y(chance(course, mileage))}
            r={6}
            fill="#003876"
            stroke="#fff"
            strokeWidth={2}
          />
        )}
        {hover != null && hover !== mileage && (
          <circle cx={x(hover)} cy={y(chance(course, hover))} r={4} fill="#fff" stroke="#003876" strokeWidth={2} />
        )}
      </svg>
      {shown != null && (
        <div
          className="pointer-events-none absolute top-0 whitespace-nowrap rounded-[8px] bg-ink px-2 py-1 text-[12px] font-semibold text-white tabular-nums shadow"
          style={{ left: x(shown), transform: `translateX(${x(shown) > W * 0.6 ? '-100%' : '0'})` }}
        >
          {shown}점 → {pct(chance(course, shown))}
        </div>
      )}
    </div>
  )
}
