import { DEMO_BLOCKS, TONE_CLASS, blockDelay } from '@/libs/demoPlan'

const DAYS = ['월', '화', '수', '목', '금']
const HOURS = [9, 10, 11, 12, 13, 14, 15, 16, 17]

// 한 시간 높이는 --row 로 조절
const rows = (n: number) => `calc(var(--row) * ${n})`

export function TimetableAnimation() {
  return (
    <figure
      className="w-full [--row:2.25rem] md:[--row:2.75rem]"
      aria-label="시간표 예시. 6과목이 주중에 배치된 모습"
    >
      <div className="grid grid-cols-[2.25rem_repeat(5,1fr)]">
        <div />
        {DAYS.map((d) => (
          <div key={d} className="pb-3 text-center text-[13px] font-semibold text-muted">
            {d}
          </div>
        ))}

        <div className="relative" style={{ height: rows(HOURS.length) }}>
          {HOURS.map((h, i) => (
            <span
              key={h}
              className="absolute left-0 -translate-y-1/2 text-[11px] tabular-nums text-muted"
              style={{ top: rows(i) }}
            >
              {h}
            </span>
          ))}
        </div>

        {DAYS.map((d, dayIndex) => (
          <div
            key={d}
            className="relative border-b border-l border-line last:border-r"
            style={{
              height: rows(HOURS.length),
              backgroundImage:
                'repeating-linear-gradient(to bottom, var(--color-line) 0 1px, transparent 1px var(--row))',
            }}
          >
            {DEMO_BLOCKS.map((b, order) =>
              b.day === dayIndex ? (
                <div
                  key={b.name}
                  className={`animate-block-in absolute inset-x-1 flex flex-col justify-between rounded-[5px] px-2 py-1.5 md:px-2.5 md:py-2 ${TONE_CLASS[b.tone]}`}
                  style={{
                    top: `calc(${rows(b.start)} + 3px)`,
                    height: `calc(${rows(b.length)} - 6px)`,
                    animationDelay: blockDelay(order),
                  }}
                >
                  <span className="truncate text-[12px] font-semibold leading-tight md:text-[13px]">
                    {b.name}
                  </span>
                  <span className="text-[13px] font-bold tabular-nums md:text-[15px]">{b.mileage}</span>
                </div>
              ) : null,
            )}
          </div>
        ))}
      </div>
    </figure>
  )
}
