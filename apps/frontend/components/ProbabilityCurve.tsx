// 마일리지를 몇 점 걸면 들어갈 수 있는지를 보여주는 예시 곡선. 실제 데이터 아님.

const W = 560
const H = 300
const PAD = { left: 44, right: 16, top: 16, bottom: 40 }
const X_MAX = 36

const x = (m: number) => PAD.left + (m / X_MAX) * (W - PAD.left - PAD.right)
const y = (p: number) => PAD.top + (1 - p) * (H - PAD.top - PAD.bottom)

const logistic = (m: number, center: number) => 1 / (1 + Math.exp(-(m - center) / 2.6))

const STEPS = Array.from({ length: 73 }, (_, i) => i / 2) // 0 ~ 36, 0.5 간격

const line = (center: number) =>
  STEPS.map((m, i) => `${i ? 'L' : 'M'}${x(m).toFixed(1)} ${y(logistic(m, center)).toFixed(1)}`).join(
    '',
  )

// 위쪽 경계(가장 낙관적)와 아래쪽 경계(가장 비관적) 사이를 칠한 띠
const band = (low: number, high: number) => {
  const upper = STEPS.map((m) => `${x(m).toFixed(1)} ${y(logistic(m, low)).toFixed(1)}`)
  const lower = [...STEPS]
    .reverse()
    .map((m) => `${x(m).toFixed(1)} ${y(logistic(m, high)).toFixed(1)}`)
  return `M${upper.join('L')}L${lower.join('L')}Z`
}

const CENTER = 15

export function ProbabilityCurve() {
  return (
    <figure className="w-full">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full"
        role="img"
        aria-label="걸 마일리지가 많을수록 합격 가능성이 올라가는 예시 곡선. 기록이 적은 과목은 범위가 넓다."
      >
        {/* 격자 */}
        {[0, 0.5, 1].map((p) => (
          <g key={p}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(p)} y2={y(p)} stroke="var(--color-line)" />
            <text x={PAD.left - 10} y={y(p) + 4} textAnchor="end" fontSize="12" fill="var(--color-muted)">
              {p * 100}%
            </text>
          </g>
        ))}
        {[0, 12, 24, 36].map((m) => (
          <text key={m} x={x(m)} y={H - 16} textAnchor="middle" fontSize="12" fill="var(--color-muted)">
            {m}
          </text>
        ))}

        {/* 기록이 적은 과목: 넓은 범위 */}
        <path d={band(CENTER - 6, CENTER + 6)} fill="var(--color-lime)" fillOpacity="0.55" />
        {/* 기록이 많은 과목: 좁은 범위 */}
        <path d={band(CENTER - 1.5, CENTER + 1.5)} fill="var(--color-navy)" fillOpacity="0.18" />
        <path d={line(CENTER)} fill="none" stroke="var(--color-navy)" strokeWidth="2.5" />
      </svg>

      <figcaption className="mt-4 flex flex-wrap gap-x-6 gap-y-2 pl-11 text-[13px] text-muted">
        <span className="flex items-center gap-2">
          <span className="h-3 w-3 bg-navy/20" />
          지난 결과가 많은 과목
        </span>
        <span className="flex items-center gap-2">
          <span className="h-3 w-3 bg-lime" />
          지난 결과가 적은 과목
        </span>
        <span>가로: 건 마일리지, 세로: 합격 가능성 (예시)</span>
      </figcaption>
    </figure>
  )
}
