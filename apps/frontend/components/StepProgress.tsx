import Link from 'next/link'
import {
  COURSES_HREF,
  MILEAGE_HREF,
  PRIORITIES_HREF,
  RESULTS_HREF,
  SEMESTER_HREF,
  TIMES_HREF,
} from '@/libs/routes'

// 시간표 만들기 단계
const STEPS: { label: string; href: string }[] = [
  { label: '이번 학기 정보', href: SEMESTER_HREF },
  { label: '과목', href: COURSES_HREF },
  { label: '시간', href: TIMES_HREF },
  { label: '우선순위', href: PRIORITIES_HREF },
  { label: '시간표', href: RESULTS_HREF },
  { label: '마일리지', href: MILEAGE_HREF },
]

/** 위쪽 진행 표시. 지나온 단계와 지금 단계는 파란 막대, 남은 단계는 점선. */
export function StepProgress({ current }: { current: number }) {
  return (
    <nav aria-label="시간표 만들기 단계">
      <ol className="grid gap-1.5 sm:gap-2"
        style={{ gridTemplateColumns: `repeat(${STEPS.length}, minmax(0, 1fr))` }}>
        {STEPS.map((step, i) => {
          const n = i + 1
          const done = n < current
          const now = n === current
          const label = (
            <>
              <span
                aria-hidden
                className={`block ${
                  done || now
                    ? 'h-1.5 rounded-full bg-navy'
                    : 'my-0.5 h-0.5 border-t-2 border-dashed border-[#c5cfdd]'
                }`}
              />
              <span
                className={`mt-2 block truncate text-[12px] sm:text-[13px] ${
                  now ? 'font-semibold text-navy' : done ? 'text-ink' : 'text-[#a0a8b6]'
                }`}
              >
                <span className="tabular-nums">{n}</span> {step.label}
              </span>
            </>
          )
          return (
            <li key={step.label} aria-current={now ? 'step' : undefined}>
              {done ? (
                <Link href={step.href} className="block hover:opacity-80">
                  {label}
                </Link>
              ) : (
                label
              )}
            </li>
          )
        })}
      </ol>
      <p className="sr-only">
        {STEPS.length}단계 중 {current}단계
      </p>
    </nav>
  )
}
