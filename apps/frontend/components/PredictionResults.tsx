// 예측 엔진 성능. 연픽 내부 데이터로 가상 수강신청을 2000회 돌려 잰 값 (2026-1학기 기준).

type Row = { label: string; value: number; kind: 'base' | 'yonpick' | 'ceiling' }

const FIRST_CHOICE: Row[] = [
  { label: '균등 분배', value: 68, kind: 'base' },
  { label: '연세대 평균', value: 74, kind: 'base' },
  { label: '연픽 추천 분배', value: 83, kind: 'yonpick' },
  { label: '이번 학기 마일리지 컷을 미리 알 때', value: 86, kind: 'ceiling' },
]

const PASSED_COURSES: Row[] = [
  { label: '균등 분배', value: 4.0, kind: 'base' },
  { label: '연세대 평균', value: 4.2, kind: 'base' },
  { label: '연픽 추천 분배', value: 4.4, kind: 'yonpick' },
  { label: '이번 학기 마일리지 컷을 미리 알 때', value: 5.1, kind: 'ceiling' },
]

// 표시한 합격 확률과 실제로 붙은 비율
const CALIBRATION = [
  { shown: '80%', shownAt: 80, low: 76, high: 82 },
  { shown: '95% 이상', shownAt: 95, low: 94, high: 96 },
]

const DOT: Record<Row['kind'], string> = {
  base: 'bg-[#aab4c3]',
  yonpick: 'bg-navy ring-4 ring-navy/15',
  // 이론상 최대: 실제로는 알 수 없는 값이라 속이 빈 점선 점으로 구분한다
  ceiling: 'border-2 border-dashed border-navy bg-white',
}

// 값들이 몰려 있어 0부터 그리면 차이가 안 보인다. 눈금을 [min, max] 로 좁히고
// 막대 대신 점을 써서 (막대 길이로 크기를 읽지 않게) 눈금 숫자를 함께 보여 준다
function Dots({
  title,
  rows,
  min,
  max,
  ticks,
  format,
  delta,
}: {
  title: string
  rows: Row[]
  min: number
  max: number
  ticks: number[]
  format: (v: number) => string
  delta: (v: number) => string
}) {
  const pos = (v: number) => `${((v - min) / (max - min)) * 100}%`
  const base = rows[0].value
  return (
    <figure className="rounded-[16px] border border-line bg-white p-6 md:p-7">
      <figcaption className="text-[16px] font-bold text-ink">{title}</figcaption>
      <ul className="relative mt-6 flex flex-col gap-4">
        {rows.map((r, i) => (
          <li key={r.label}>
            <div className="flex items-baseline justify-between gap-3">
              <span
                className={`text-[14px] ${r.kind === 'yonpick' ? 'font-bold text-navy' : 'text-muted'}`}
              >
                {r.label}
              </span>
              <span className="flex items-baseline gap-2">
                {i > 0 ? (
                  <span
                    className={`rounded-full px-1.5 text-[12px] font-semibold tabular-nums ${r.kind === 'yonpick' ? 'bg-lime text-ink' : 'text-muted'}`}
                  >
                    {delta(r.value - base)}
                  </span>
                ) : (
                  <span className="rounded-full border border-[#d9dfe8] px-1.5 text-[12px] font-semibold text-muted">
                    기준치
                  </span>
                )}
                <span
                  className={`text-[16px] tabular-nums ${r.kind === 'yonpick' ? 'font-extrabold text-navy' : 'font-semibold text-ink'}`}
                >
                  {format(r.value)}
                </span>
              </span>
            </div>
            <div className="relative mt-2 h-3.5">
              {/* 눈금 선 */}
              {ticks.map((tk) => (
                <span
                  key={tk}
                  className="absolute inset-y-0 w-px bg-line"
                  style={{ left: pos(tk) }}
                  aria-hidden
                />
              ))}
              <span className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-[#d9dfe8]" aria-hidden />
              {/* 균등 분배에서 이 값까지 */}
              {i > 0 && (
                <span
                  className={`absolute top-1/2 h-[3px] -translate-y-1/2 rounded-full ${r.kind === 'yonpick' ? 'bg-navy' : 'bg-[#aab4c3]'}`}
                  style={{ left: pos(base), width: `calc(${pos(r.value)} - ${pos(base)})` }}
                  aria-hidden
                />
              )}
              <span
                className={`absolute top-1/2 size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full ${DOT[r.kind]}`}
                style={{ left: pos(r.value) }}
                aria-hidden
              />
            </div>
          </li>
        ))}
      </ul>
      <div className="relative mt-2 h-4 text-[12px] tabular-nums text-muted">
        {ticks.map((tk) => (
          <span key={tk} className="absolute -translate-x-1/2" style={{ left: pos(tk) }}>
            {format(tk)}
          </span>
        ))}
      </div>
    </figure>
  )
}

// 70% ~ 100% 구간에서 표시 확률(점)과 실제 비율(띠)을 나란히 보여 준다
const C_MIN = 70
const at = (p: number) => `${((p - C_MIN) / (100 - C_MIN)) * 100}%`

function Calibration() {
  return (
    <figure className="rounded-[16px] border border-line bg-white p-6 md:p-7">
      <figcaption className="text-[16px] font-bold text-ink">표시한 확률과 실제로 붙은 비율</figcaption>
      <ul className="mt-6 flex flex-col gap-6">
        {CALIBRATION.map((c) => (
          <li key={c.shown}>
            <p className="text-[14px] text-muted">
              <span className="font-semibold text-ink">{c.shown}</span>로 표시한 과목 → 실제{' '}
              <span className="font-bold text-navy tabular-nums">
                {c.low}~{c.high}%
              </span>
            </p>
            <div className="relative mt-2 h-3 w-full rounded-full bg-[#f2f4f7]">
              <div
                className="absolute inset-y-0 rounded-full bg-navy"
                style={{ left: at(c.low), width: `calc(${at(c.high)} - ${at(c.low)})` }}
              />
              <span
                className="absolute top-1/2 size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-lime ring-1 ring-ink/30"
                style={{ left: at(c.shownAt) }}
                aria-hidden
              />
            </div>
          </li>
        ))}
      </ul>
      <div className="mt-3 flex justify-between text-[12px] tabular-nums text-muted">
        <span>70%</span>
        <span>85%</span>
        <span>100%</span>
      </div>
      <p className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-muted">
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-full bg-lime ring-1 ring-ink/30" /> 연픽이 표시한 확률
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-4 rounded-full bg-navy" /> 실제로 붙은 비율
        </span>
      </p>
    </figure>
  )
}

const FAQ = [
  {
    q: '연픽을 쓰면 원하는 수업을 들을 수 있나요?',
    a: [
      '지난 2026-1학기 실제 수강신청 결과로 비교해봤어요.',
      '연픽 추천대로 마일리지를 걸면 가장 듣고 싶은 과목 (마일리지를 가장 많이 건 과목) 수강에 성공할 확률은 약 81~85%였어요.',
      '반면 내부 데이터를 통해 확인한 결과, 연세대 학생들은 1순위 과목 수강에 74.5% 성공했고, 6개 과목 중 평균 4.2개 수강에 성공했어요.',
      '다른 학생들이 몇 점 걸지 미리 안다고 해도 1순위 성공률은 최대 84~89%에요!',
      <p key="max" className="mt-1 rounded-[10px] bg-sky px-4 py-3 font-semibold text-navy">
        연픽은{' '}
        <mark className="rounded-[4px] bg-lime px-1 text-ink">이론 상 최대치에 근접하게</mark>{' '}
        마일리지를 분배해줘요.
      </p>,
    ],
  },
  {
    q: '연픽이 보여주는 합격 확률은 믿을만 한가요?',
    a: [
      '2026-1학기 데이터를 통해 측정한 결과, 성공 확률 80%라고 표시된 과목에 실제로 붙은 비율은 76~82%, 95% 이상이라고 표시된 과목은 94~96%가 붙었어요!',
      <p
        key="no-guarantee"
        className="mt-1 rounded-[10px] border border-[#f3c19c] bg-[#fff7f3] px-4 py-3 font-semibold text-[#9a3f0c]"
      >
        다만, 연픽이 보여주는 확률은 예측일 뿐{' '}
        <strong className="font-extrabold underline decoration-2 underline-offset-4">
          수강 성공을 보장하지 않아요!
        </strong>
      </p>,
      '수강편람의 갑작스런 변동, 학생 심리 변화 등 다양한 변수에 의해 결과는 얼마든지 달라질 수 있어요.',
    ],
  },
]

export function PredictionResults() {
  return (
    <div className="mt-12 flex flex-col gap-10">
      <div className="flex flex-wrap items-end gap-x-4 gap-y-1">
        <p className="text-[48px] font-extrabold leading-none tracking-[-0.03em] text-navy md:text-[56px]">
          96%
        </p>
        <p className="pb-1 text-[15px] text-muted">
          연픽 추천 분배는 이론상 최대치의 약 96% 수준이에요
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Dots
          title="1순위 과목 수강"
          rows={FIRST_CHOICE}
          min={60}
          max={90}
          ticks={[60, 70, 80, 90]}
          format={(v) => `${v}%`}
          delta={(d) => `+${d}%p`}
        />
        <Dots
          title="6과목 중 평균 수강 성공 과목 수"
          rows={PASSED_COURSES}
          min={3.5}
          max={5.5}
          ticks={[3.5, 4.5, 5.5]}
          format={(v) => `${v.toFixed(1)}개`}
          delta={(d) => `+${d.toFixed(1)}개`}
        />
        <Calibration />
      </div>

      <p className="flex flex-wrap items-center gap-x-5 gap-y-1 text-[12px] text-muted">
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-full bg-[#aab4c3]" /> 비교 기준
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-full bg-navy" /> 연픽
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-full border-2 border-dashed border-navy bg-white" /> 이론상 최대
          (마일리지 컷을 미리 알 때)
        </span>
        <span>· 연픽 내부 데이터를 통한 가상 수강 신청을 2000회 진행하여 측정한 수치입니다.</span>
      </p>

      {/* 답은 눌러야 보인다. 질문 줄 전체가 버튼이다 */}
      <div className="grid items-start gap-x-12 md:grid-cols-2">
        {FAQ.map((f) => (
          <details key={f.q} className="group border-t border-[#d9dfe8]">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-4 py-5 [&::-webkit-details-marker]:hidden">
              <span className="text-[18px] font-bold text-ink">Q. {f.q}</span>
              {/* 아래 화살표 아이콘. 열리면 뒤집힌다 */}
              <svg
                viewBox="0 0 24 24"
                className="size-6 shrink-0 text-navy transition-transform group-open:rotate-180"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden
              >
                <path d="M6 9l6 6 6-6" />
              </svg>
            </summary>
            <div className="flex flex-col gap-2 pb-6 text-[15px] leading-[1.7] text-muted">
              {f.a.map((line) => (typeof line === 'string' ? <p key={line}>{line}</p> : line))}
            </div>
          </details>
        ))}
      </div>
    </div>
  )
}
