import { BUDGET, DEMO_BLOCKS, TONE_CLASS, blockDelay } from '@/libs/demoPlan'

const TICKS = [0, 12, 24, 36, 48, 60, 72]
const pct = (m: number) => `${(m / BUDGET) * 100}%`

// 마일리지 72를 한 줄 자로 보여주고, 시간표 블록과 같은 순서로 구간을 채운다
export function MileageRuler() {
  const used = DEMO_BLOCKS.reduce((sum, b) => sum + b.mileage, 0)

  return (
    <div aria-label={`마일리지 ${BUDGET} 중 ${used}을 6과목에 나눈 예시`}>
      <div className="flex items-baseline justify-between text-[13px] md:text-[14px]">
        <span className="font-semibold text-ink">
          마일리지 <span className="tabular-nums">{used}</span> / {BUDGET}
        </span>
        <span className="text-muted">과목 6개</span>
      </div>

      <div className="relative mt-3 flex h-14 w-full overflow-hidden bg-[#f3f5f9] md:h-16">
        {DEMO_BLOCKS.map((b, order) => (
          <div
            key={b.name}
            className={`animate-seg-in flex h-full flex-col justify-between border-r-2 border-white px-2 py-1.5 last:border-r-0 md:px-3 md:py-2 ${TONE_CLASS[b.tone]}`}
            style={{ width: pct(b.mileage), animationDelay: blockDelay(order) }}
          >
            <span className="hidden truncate text-[12px] font-semibold leading-tight sm:block md:text-[13px]">
              {b.name}
            </span>
            <span className="mt-auto text-[13px] font-bold tabular-nums md:text-[15px]">
              {b.mileage}
            </span>
          </div>
        ))}

      </div>

      <div className="relative mt-2 h-4 text-[11px] tabular-nums text-muted">
        {TICKS.map((t) => (
          <span
            key={t}
            className="absolute -translate-x-1/2 first:translate-x-0 last:-translate-x-full"
            style={{ left: pct(t) }}
          >
            {t}
          </span>
        ))}
      </div>
    </div>
  )
}
