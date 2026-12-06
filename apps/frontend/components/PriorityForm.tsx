'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useRef, useState } from 'react'
import type { PriorityPlanQuery } from '@/__generated__/graphql'
import { ME } from '@/graphql/client/auth/queries'
import { SAVE_PRIORITY_PLAN } from '@/graphql/client/priorities/mutations'
import { PRIORITY_PLAN } from '@/graphql/client/priorities/queries'
import { errorMessage } from '@/libs/graphqlError'
import {
  LOGIN_HREF,
  PRIORITIES_HREF,
  RESULTS_HREF,
  SEMESTER_HREF,
  TIMES_HREF,
} from '@/libs/routes'

type Plan = PriorityPlanQuery['priorityPlan']
type Allocation = 'top_first' | 'balanced'

// 값은 engine 의 Priority 와 같다
const ITEMS: Record<string, { title: string; note: string }> = {
  admission: { title: '꼭 붙기', note: '합격할 가능성이 높은 시간표' },
  rating: { title: '학생 선호도', note: '지난 학기에 신청이 몰린 교수의 수업' },
  location: { title: '가까운 강의실', note: '수업 사이 이동이 짧게' },
  time: { title: '좋아하는 시간', note: '3단계에서 칠한 시간에 맞추기' },
  free_day: { title: '공강', note: '수업 없는 요일 만들기' },
}

const ALLOCATIONS: { value: Allocation; title: string; note: string }[] = [
  {
    value: 'top_first',
    title: '중요한 과목 확실히',
    note: '꼭 들을 과목에 마일리지를 몰아서 그 과목부터 확실히 붙어요.',
  },
  {
    value: 'balanced',
    title: '골고루 붙기',
    note: '여러 과목이 고르게 붙도록 나눠 걸어요.',
  },
]

type Anchor = 'front' | 'back' | null

const ANCHORS: { value: Anchor; title: string; note: string }[] = [
  { value: 'front', title: '앞쪽', note: '정문 쪽' },
  { value: 'back', title: '뒤쪽', note: '후문 쪽' },
  { value: null, title: '상관없어요', note: '어디든' },
]

export function PriorityForm() {
  const router = useRouter()
  const me = useQuery(ME)
  const loggedOut = !me.loading && !me.data?.me
  const plan = useQuery(PRIORITY_PLAN, me.data?.me ? {} : skipToken)
  const info = plan.data?.priorityPlan
  const noStatus = info != null && !info.hasStatus

  useEffect(() => {
    if (loggedOut) router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(PRIORITIES_HREF)}`)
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
  const [order, setOrder] = useState<string[]>(info.priorities)
  const [allocation, setAllocation] = useState<Allocation>(
    info.allocation === 'balanced' ? 'balanced' : 'top_first',
  )
  const [serverError, setServerError] = useState<string | null>(null)
  const [anchor, setAnchor] = useState<Anchor>(
    info.anchor === 'front' || info.anchor === 'back' ? info.anchor : null,
  )
  const router = useRouter()
  const [save, { loading }] = useMutation(SAVE_PRIORITY_PLAN, {
    refetchQueries: ['PriorityPlan'],
  })

  const touch = () => setServerError(null)
  const move = (from: number, to: number) => {
    if (to < 0 || to >= order.length || from === to) return
    const next = [...order]
    const [item] = next.splice(from, 1)
    next.splice(to, 0, item)
    setOrder(next)
    touch()
  }

  return (
    <form
      className="mt-10 flex flex-col gap-10"
      aria-label={`${info.year}학년도 ${info.term}학기 우선순위`}
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        if (loading) return
        touch()
        // 4단계를 저장하고 결과 화면으로 간다. 시간표는 결과 화면이 만든다
        save({ variables: { priorities: order, allocation, anchor } })
          .then(() => router.push(RESULTS_HREF))
          .catch((error) => setServerError(errorMessage(error)))
      }}
    >
      <p className="-mb-4 text-[15px] leading-[1.7] text-muted">
        <strong className="font-bold text-navy">그대로 두어도 돼요.</strong>{' '}
        {info.fromPrevious
          ? '지난 학기에 정한 순서로 채워 뒀어요.'
          : '기본 순서로 채워 뒀어요.'}
      </p>

      <div className="grid grid-cols-1 gap-10 lg:grid-cols-2 lg:gap-12">
        <section aria-labelledby="order-title">
          <h2 id="order-title" className="text-[14px] font-semibold text-ink">
            무엇이 가장 중요해요?
          </h2>
          <p className="mt-1 text-[13px] text-muted">
            위에 있을수록 중요해요. 끌거나 화살표로 순서를 바꿔요.
          </p>
          <RankList order={order} onMove={move} />
        </section>

        <div className="flex flex-col gap-10">
          <section aria-labelledby="allocation-title">
            <h2 id="allocation-title" className="text-[14px] font-semibold text-ink">
              마일리지는 어떻게 걸까요?
            </h2>
            <div
              role="radiogroup"
              aria-labelledby="allocation-title"
              className="mt-3 flex flex-col gap-2"
            >
              {ALLOCATIONS.map((a) => {
                const checked = allocation === a.value
                return (
                  <button
                    key={a.value}
                    type="button"
                    role="radio"
                    aria-checked={checked}
                    onClick={() => {
                      setAllocation(a.value)
                      touch()
                    }}
                    className={`flex items-start gap-3 rounded-[12px] border p-4 text-left transition-colors ${
                      checked ? 'border-navy bg-[#f2f6fb]' : 'border-line hover:border-[#c5cfdd]'
                    }`}
                  >
                    <span
                      aria-hidden
                      className={`mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full border-2 ${
                        checked ? 'border-navy' : 'border-[#c5cfdd]'
                      }`}
                    >
                      {checked && <span className="size-2.5 rounded-full bg-navy" />}
                    </span>
                    <span>
                      <span className="block text-[15px] font-semibold text-ink">{a.title}</span>
                      <span className="mt-0.5 block text-[13px] leading-[1.6] text-muted">
                        {a.note}
                      </span>
                    </span>
                  </button>
                )
              })}
            </div>
          </section>

          <section aria-labelledby="anchor-title">
            <h2 id="anchor-title" className="text-[14px] font-semibold text-ink">
              수업은 캠퍼스 어느 쪽에 모을까요?
            </h2>
            <p className="mt-1 text-[13px] text-muted">
              고른 쪽 강의실에 수업이 모이도록 해요. 원하는 과목이 없으면 다른 곳도 넣어요.
            </p>
            <div
              role="radiogroup"
              aria-labelledby="anchor-title"
              className="mt-3 grid grid-cols-3 gap-2"
            >
              {ANCHORS.map((a) => {
                const checked = anchor === a.value
                return (
                  <button
                    key={a.title}
                    type="button"
                    role="radio"
                    aria-checked={checked}
                    onClick={() => {
                      setAnchor(a.value)
                      touch()
                    }}
                    className={`flex h-16 flex-col items-center justify-center rounded-[12px] border transition-colors ${
                      checked
                        ? 'border-navy bg-[#f2f6fb] text-navy'
                        : 'border-line text-ink hover:border-[#c5cfdd]'
                    }`}
                  >
                    <span className="text-[15px] font-semibold">{a.title}</span>
                    <span className={`text-[12px] ${checked ? 'text-navy/70' : 'text-muted'}`}>
                      {a.note}
                    </span>
                  </button>
                )
              })}
            </div>
          </section>
        </div>
      </div>

      <div className="flex flex-col gap-3 border-t border-line pt-8 sm:flex-row sm:items-center">
        <Link
          href={TIMES_HREF}
          className="flex h-13 items-center justify-center rounded-full border border-[#d9dfe8] px-8 text-[16px] text-ink transition-colors hover:border-navy"
        >
          이전
        </Link>
        <button
          type="submit"
          disabled={loading}
          className="h-13 w-full rounded-full bg-navy px-10 text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd] sm:w-auto"
        >
          {loading ? '저장하는 중' : '시간표 만들기'}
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

function RankList({ order, onMove }: { order: string[]; onMove: (from: number, to: number) => void }) {
  // 손잡이를 끌면 지나간 거리만큼 위아래 칸과 자리를 바꾼다
  const drag = useRef<{ index: number; y: number; height: number } | null>(null)
  const [dragging, setDragging] = useState<string | null>(null)

  return (
    <ol className="mt-3 flex select-none flex-col gap-2">
      {order.map((key, i) => {
        const item = ITEMS[key] ?? { title: key, note: '' }
        return (
          <li
            key={key}
            className={`flex items-center gap-3 rounded-[12px] border bg-white py-2 pl-2 pr-2 transition-shadow ${
              dragging === key ? 'border-navy shadow-md' : 'border-line'
            }`}
          >
            <span
              aria-hidden
              onPointerDown={(e) => {
                e.preventDefault()
                const row = e.currentTarget.closest('li')
                drag.current = { index: i, y: e.clientY, height: (row?.offsetHeight ?? 56) + 8 }
                e.currentTarget.setPointerCapture(e.pointerId)
                setDragging(key)
              }}
              onPointerMove={(e) => {
                const d = drag.current
                if (!d) return
                const delta = e.clientY - d.y
                if (Math.abs(delta) < d.height / 2) return
                const to = d.index + (delta > 0 ? 1 : -1)
                if (to < 0 || to >= order.length) return
                onMove(d.index, to)
                drag.current = { ...d, index: to, y: d.y + (delta > 0 ? d.height : -d.height) }
              }}
              onPointerUp={() => {
                drag.current = null
                setDragging(null)
              }}
              onPointerCancel={() => {
                drag.current = null
                setDragging(null)
              }}
              className="flex h-10 w-7 shrink-0 cursor-grab touch-none items-center justify-center text-[#a0a8b6] active:cursor-grabbing"
            >
              <svg viewBox="0 0 10 16" className="h-4 w-2.5" fill="currentColor">
                <circle cx="2" cy="2" r="1.5" />
                <circle cx="8" cy="2" r="1.5" />
                <circle cx="2" cy="8" r="1.5" />
                <circle cx="8" cy="8" r="1.5" />
                <circle cx="2" cy="14" r="1.5" />
                <circle cx="8" cy="14" r="1.5" />
              </svg>
            </span>
            <span
              className={`flex size-7 shrink-0 items-center justify-center rounded-full text-[13px] font-bold tabular-nums ${
                i === 0 ? 'bg-navy text-white' : 'bg-[#e8eef7] text-navy'
              }`}
            >
              {i + 1}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-[15px] font-semibold text-ink">{item.title}</span>
              <span className="block truncate text-[12px] text-muted">{item.note}</span>
            </span>
            <span className="flex shrink-0 gap-0.5">
              <button
                type="button"
                disabled={i === 0}
                onClick={() => onMove(i, i - 1)}
                aria-label={`${item.title} 위로`}
                className="flex size-9 items-center justify-center rounded-full text-muted hover:bg-[#f1f4f8] hover:text-ink disabled:opacity-30 disabled:hover:bg-transparent"
              >
                ▲
              </button>
              <button
                type="button"
                disabled={i === order.length - 1}
                onClick={() => onMove(i, i + 1)}
                aria-label={`${item.title} 아래로`}
                className="flex size-9 items-center justify-center rounded-full text-muted hover:bg-[#f1f4f8] hover:text-ink disabled:opacity-30 disabled:hover:bg-transparent"
              >
                ▼
              </button>
            </span>
          </li>
        )
      })}
    </ol>
  )
}
