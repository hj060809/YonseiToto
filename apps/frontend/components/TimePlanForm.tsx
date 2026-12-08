'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useId, useRef, useState } from 'react'
import type { TimePlanQuery } from '@/__generated__/graphql'
import { ME } from '@/graphql/client/auth/queries'
import { SAVE_TIME_PLAN } from '@/graphql/client/times/mutations'
import { TIME_PLAN } from '@/graphql/client/times/queries'
import { errorMessage } from '@/libs/graphqlError'
import {
  COURSES_HREF,
  LOGIN_HREF,
  PRIORITIES_HREF,
  SEMESTER_HREF,
  TIMES_HREF,
} from '@/libs/routes'

type Plan = TimePlanQuery['timePlan']
type Kind = 'blocked' | 'avoid' | 'prefer'

const DAYS = ['월', '화', '수', '목', '금', '토']
// 1교시는 9시에 시작한다. 낮(1~9교시)만 먼저 보여 주고 저녁(10~12교시)은 펼쳐서 본다
const DAY_PERIODS = 9
const ALL_PERIODS = 12
const hourOf = (period: number) => period + 8

const BRUSHES: { kind: Kind; label: string; note: string }[] = [
  { kind: 'blocked', label: '수업 안 돼요', note: '알바, 통학처럼 꼭 비워야 하는 시간' },
  { kind: 'avoid', label: '피하고 싶어요', note: '되도록 비우고 싶은 시간' },
  { kind: 'prefer', label: '이때가 좋아요', note: '수업을 모으고 싶은 시간' },
]
const CELL_STYLE: Record<Kind, string> = {
  blocked: 'bg-[#3b4456] text-white',
  avoid: 'bg-[#fde3cf] text-[#9a3f0c]',
  prefer: 'bg-[#d3e2f5] text-navy',
}
const SWATCH: Record<Kind, string> = {
  blocked: 'bg-[#3b4456]',
  avoid: 'bg-[#fde3cf] border border-[#f3c19c]',
  prefer: 'bg-[#d3e2f5] border border-[#a9c3e6]',
}
const KIND_LABEL: Record<Kind, string> = {
  blocked: '수업 안 돼요',
  avoid: '피하고 싶어요',
  prefer: '좋아요',
}

const toKind = (v: string): Kind => (v === 'blocked' || v === 'prefer' ? v : 'avoid')
const keyOf = (day: number, period: number) => `${day}-${period}`

export function TimePlanForm() {
  const router = useRouter()
  const me = useQuery(ME)
  const loggedOut = !me.loading && !me.data?.me
  const plan = useQuery(TIME_PLAN, me.data?.me ? {} : skipToken)
  const info = plan.data?.timePlan
  const noStatus = info != null && !info.hasStatus

  useEffect(() => {
    if (loggedOut) router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(TIMES_HREF)}`)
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
  const [slots, setSlots] = useState<Map<string, Kind>>(
    () => new Map(info.slots.map((s) => [keyOf(s.day, s.period), toKind(s.kind)])),
  )
  const [freeDays, setFreeDays] = useState<number[]>(info.freeDays)
  const [brush, setBrush] = useState<Kind>('blocked')
  const [keepMeal, setKeepMeal] = useState(info.keepMealTime)
  const [maxClasses, setMaxClasses] = useState<number | null>(info.maxClassesPerDay ?? null)
  const [maxConsecutive, setMaxConsecutive] = useState<number | null>(info.maxConsecutive ?? null)
  const [evening, setEvening] = useState(() => info.slots.some((s) => s.period > DAY_PERIODS))
  const [serverError, setServerError] = useState<string | null>(null)
  const [save, { loading }] = useMutation(SAVE_TIME_PLAN, { refetchQueries: ['TimePlan'] })

  const touch = () => setServerError(null)
  const updateSlots = (fn: (next: Map<string, Kind>) => void) => {
    setSlots((prev) => {
      const next = new Map(prev)
      fn(next)
      return next
    })
    touch()
  }
  const toggleDay = (day: number) => {
    setFreeDays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day].sort(),
    )
    touch()
  }
  const tooManyFree = freeDays.length >= 5
  const periods = evening ? ALL_PERIODS : DAY_PERIODS

  return (
    <form
      className="mt-10 flex flex-col gap-10"
      aria-label={`${info.year}학년도 ${info.term}학기 시간`}
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        if (tooManyFree || loading) return
        touch()
        save({
          variables: {
            input: {
              slots: [...slots].map(([key, kind]) => {
                const [day, period] = key.split('-').map(Number)
                return { day, period, kind }
              }),
              freeDays,
              keepMealTime: keepMeal,
              maxClassesPerDay: maxClasses,
              maxConsecutive,
            },
          },
        })
          .then(() => router.push(PRIORITIES_HREF))
          .catch((error) => setServerError(errorMessage(error)))
      }}
    >
      <p className="-mb-4 text-[15px] leading-[1.7] text-muted">
        <strong className="font-bold text-navy">비워 두면 아무 시간이나 괜찮다는 뜻이에요.</strong>{' '}
        {info.fromPrevious
          ? '지난 학기에 고른 시간으로 채워 뒀어요. 바뀐 것만 고쳐요.'
          : '신경 쓰이는 시간만 칠해요.'}
      </p>

      <div className="grid grid-cols-1 gap-10 lg:grid-cols-[1.45fr_1fr] lg:gap-12">
        <section aria-labelledby="grid-title">
          <h2 id="grid-title" className="text-[14px] font-semibold text-ink">
            요일과 시간
          </h2>
          <p className="mt-1 text-[13px] text-muted">
            칸을 누르거나 끌어서 칠해요. 같은 색으로 다시 누르면 지워져요. 요일을 누르면 그날을 공강으로
            비워요.
          </p>

          <BrushPicker value={brush} onChange={setBrush} />

          <Grid
            periods={periods}
            slots={slots}
            freeDays={freeDays}
            brush={brush}
            onPaint={(cells, kind) =>
              updateSlots((next) => {
                for (const key of cells) {
                  if (kind) next.set(key, kind)
                  else next.delete(key)
                }
              })
            }
            onToggleDay={toggleDay}
          />

          <div className="mt-3 flex items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => setEvening(!evening)}
              className="text-[13px] font-semibold text-navy hover:underline"
            >
              {evening ? '저녁 교시 접기' : '저녁 교시 보기 (18시~)'}
            </button>
            {(slots.size > 0 || freeDays.length > 0) && (
              <button
                type="button"
                onClick={() => {
                  setSlots(new Map())
                  setFreeDays([])
                  touch()
                }}
                className="text-[13px] text-muted hover:text-ink hover:underline"
              >
                모두 지우기
              </button>
            )}
          </div>
          {tooManyFree && (
            <p role="alert" className="mt-2 text-[13px] text-[#c2410c]">
              공강은 네 요일까지 고를 수 있어요.
            </p>
          )}
        </section>

        <section aria-labelledby="options-title" className="flex flex-col gap-7">
          <h2 id="options-title" className="sr-only">
            하루 수업 조건
          </h2>
          <MealSwitch
            value={keepMeal}
            onChange={(v) => {
              setKeepMeal(v)
              touch()
            }}
          />
          <Choice
            label="하루에 수업은"
            value={maxClasses}
            options={[
              { value: null, label: '상관없어요' },
              { value: 2, label: '2개까지' },
              { value: 3, label: '3개까지' },
              { value: 4, label: '4개까지' },
            ]}
            onChange={(v) => {
              setMaxClasses(v)
              touch()
            }}
          />
          <Choice
            label="쉬는 시간 없이 이어지는 수업은"
            value={maxConsecutive}
            options={[
              { value: null, label: '상관없어요' },
              { value: 3, label: '3시간까지' },
              { value: 4, label: '4시간까지' },
              { value: 5, label: '5시간까지' },
            ]}
            onChange={(v) => {
              setMaxConsecutive(v)
              touch()
            }}
          />
        </section>
      </div>

      <div className="flex flex-col gap-3 border-t border-line pt-8 sm:flex-row sm:items-center">
        <Link
          href={COURSES_HREF}
          className="flex h-13 items-center justify-center rounded-full border border-[#d9dfe8] px-8 text-[16px] text-ink transition-colors hover:border-navy"
        >
          이전
        </Link>
        <button
          type="submit"
          disabled={tooManyFree || loading}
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

function BrushPicker({ value, onChange }: { value: Kind; onChange: (kind: Kind) => void }) {
  return (
    <div
      role="radiogroup"
      aria-label="칠할 색"
      className="mt-4 grid grid-cols-3 gap-1.5 rounded-[12px] bg-[#f1f4f8] p-1"
    >
      {BRUSHES.map((b) => {
        const checked = value === b.kind
        return (
          <button
            key={b.kind}
            type="button"
            role="radio"
            aria-checked={checked}
            title={b.note}
            onClick={() => onChange(b.kind)}
            className={`flex h-11 items-center justify-center gap-2 rounded-[9px] px-2 text-[13px] transition-colors sm:text-[14px] ${
              checked ? 'bg-white font-semibold text-ink shadow-sm' : 'text-muted hover:text-ink'
            }`}
          >
            <span aria-hidden className={`size-3.5 shrink-0 rounded-[4px] ${SWATCH[b.kind]}`} />
            {b.label}
          </button>
        )
      })}
    </div>
  )
}

function Grid({
  periods,
  slots,
  freeDays,
  brush,
  onPaint,
  onToggleDay,
}: {
  periods: number
  slots: Map<string, Kind>
  freeDays: number[]
  brush: Kind
  onPaint: (cells: string[], kind: Kind | null) => void
  onToggleDay: (day: number) => void
}) {
  // 끌어서 칠하기: 누른 칸이 지금 색이면 지우기, 아니면 칠하기로 정하고 지나가는 칸에 같은 일을 한다
  const drag = useRef<{ kind: Kind | null; seen: Set<string> } | null>(null)

  useEffect(() => {
    const stop = () => {
      drag.current = null
    }
    window.addEventListener('pointerup', stop)
    window.addEventListener('pointercancel', stop)
    return () => {
      window.removeEventListener('pointerup', stop)
      window.removeEventListener('pointercancel', stop)
    }
  }, [])

  const apply = (key: string) => {
    const d = drag.current
    if (!d || d.seen.has(key)) return
    d.seen.add(key)
    // 지우기는 같은 색 칸만 지운다
    if (d.kind === null && slots.get(key) !== brush) return
    onPaint([key], d.kind)
  }
  const start = (key: string) => {
    drag.current = { kind: slots.get(key) === brush ? null : brush, seen: new Set() }
    apply(key)
  }
  const paintRow = (period: number) => {
    const keys = DAYS.map((_, day) => keyOf(day, period))
    const all = keys.every((k) => slots.get(k) === brush)
    onPaint(keys, all ? null : brush)
  }

  return (
    <div
      className="mt-4 grid select-none grid-cols-[3.25rem_repeat(6,minmax(0,1fr))] gap-1"
      onPointerMove={(e) => {
        if (!drag.current) return
        const el = document.elementFromPoint(e.clientX, e.clientY)
        const key = el?.closest<HTMLElement>('[data-cell]')?.dataset.cell
        if (key) apply(key)
      }}
    >
      <span />
      {DAYS.map((name, day) => {
        const picked = freeDays.includes(day)
        // 저녁까지 모든 교시를 '수업 안 돼요'로 칠한 날도 공강이다
        const keys = Array.from({ length: ALL_PERIODS }, (_, i) => keyOf(day, i + 1))
        const allBlocked = keys.every((k) => slots.get(k) === 'blocked')
        const free = picked || allBlocked
        return (
          <button
            key={name}
            type="button"
            aria-pressed={free}
            aria-label={`${name}요일 공강`}
            // 칠해서 생긴 공강을 다시 누르면 칠한 칸을 지운다
            onClick={() => {
              if (picked || !allBlocked) onToggleDay(day)
              if (allBlocked) onPaint(keys, null)
            }}
            className={`flex h-12 flex-col items-center justify-center rounded-[8px] text-[14px] transition-colors ${
              free
                ? 'bg-navy font-semibold text-white'
                : 'font-semibold text-ink hover:bg-[#f1f4f8]'
            }`}
          >
            {name}
            <span className={`text-[10px] font-normal ${free ? 'text-white/80' : 'text-muted'}`}>
              {free ? '공강' : '공강?'}
            </span>
          </button>
        )
      })}

      {Array.from({ length: periods }, (_, i) => i + 1).map((period) => (
        <Row
          key={period}
          period={period}
          slots={slots}
          freeDays={freeDays}
          onStart={start}
          onRow={() => paintRow(period)}
        />
      ))}
    </div>
  )
}

function Row({
  period,
  slots,
  freeDays,
  onStart,
  onRow,
}: {
  period: number
  slots: Map<string, Kind>
  freeDays: number[]
  onStart: (key: string) => void
  onRow: () => void
}) {
  const meal = period === 4 || period === 5
  return (
    <>
      <button
        type="button"
        onClick={onRow}
        aria-label={`${period}교시 ${hourOf(period)}시 줄 전체 칠하기`}
        className="flex h-9 flex-col items-end justify-center rounded-[6px] pr-2 text-right hover:bg-[#f1f4f8]"
      >
        <span className="text-[12px] font-semibold leading-none text-ink tabular-nums">
          {hourOf(period)}시
        </span>
        <span className="mt-0.5 text-[10px] leading-none text-muted">
          {meal ? '점심' : `${period}교시`}
        </span>
      </button>
      {DAYS.map((name, day) => {
        const key = keyOf(day, period)
        const kind = slots.get(key)
        const free = freeDays.includes(day)
        return (
          <button
            key={key}
            type="button"
            data-cell={key}
            aria-label={`${name} ${hourOf(period)}시: ${kind ? KIND_LABEL[kind] : free ? '공강' : '비어 있음'}`}
            onPointerDown={(e) => {
              e.preventDefault()
              onStart(key)
            }}
            // 키보드로 누를 때만 (마우스, 손가락은 위에서 처리)
            onClick={(e) => {
              if (e.detail === 0) onStart(key)
            }}
            className={`h-9 touch-none rounded-[6px] text-[11px] transition-colors ${
              kind
                ? CELL_STYLE[kind]
                : free
                  ? 'bg-[repeating-linear-gradient(135deg,#e8eef7_0_6px,#f5f7fa_6px_12px)]'
                  : 'bg-[#f5f7fa] hover:bg-[#e9edf3]'
            }`}
          >
            {kind === 'blocked' ? '×' : ''}
          </button>
        )
      })}
    </>
  )
}

function MealSwitch({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  const id = useId()
  return (
    <div className="flex items-start justify-between gap-4">
      <div>
        <p id={id} className="text-[14px] font-semibold text-ink">
          점심 시간 비우기
        </p>
        <p className="mt-1 text-[13px] text-muted">12시나 13시 중 한 시간은 비워요.</p>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={value}
        aria-labelledby={id}
        onClick={() => onChange(!value)}
        className={`relative h-7 w-12 shrink-0 rounded-full transition-colors ${
          value ? 'bg-navy' : 'bg-[#cfd6e0]'
        }`}
      >
        <span
          className={`absolute top-0.5 size-6 rounded-full bg-white shadow transition-[left] ${
            value ? 'left-[1.375rem]' : 'left-0.5'
          }`}
        />
      </button>
    </div>
  )
}

function Choice({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: number | null
  options: { value: number | null; label: string }[]
  onChange: (v: number | null) => void
}) {
  const id = useId()
  return (
    <div>
      <p id={id} className="text-[14px] font-semibold text-ink">
        {label}
      </p>
      <div
        role="radiogroup"
        aria-labelledby={id}
        className="mt-2 grid grid-cols-4 gap-1 rounded-full bg-[#f1f4f8] p-0.5"
      >
        {options.map((o) => {
          const checked = value === o.value
          return (
            <button
              key={o.label}
              type="button"
              role="radio"
              aria-checked={checked}
              onClick={() => onChange(o.value)}
              className={`h-9 whitespace-nowrap rounded-full px-1 text-[13px] transition-colors ${
                checked ? 'bg-navy font-semibold text-white' : 'text-muted hover:text-ink'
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
