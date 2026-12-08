// 마일리지를 몇 점 걸면 들어갈 수 있는지를 보여주는 예시 곡선. 실제 데이터 아님.

const W = 560
const H = 300
const PAD = { left: 64, right: 16, top: 24, bottom: 60 }
const X_MAX = 36

const x = (m: number) => PAD.left + (m / X_MAX) * (W - PAD.left - PAD.right)
const y = (p: number) => PAD.top + (1 - p) * (H - PAD.top - PAD.bottom)

const CENTER = 15
const chance = (m: number) => 1 / (1 + Math.exp(-(m - CENTER) / 2.6))

const STEPS = Array.from({ length: 73 }, (_, i) => i / 2) // 0 ~ 36, 0.5 간격

const LINE = STEPS.map(
  (m, i) => `${i ? 'L' : 'M'}${x(m).toFixed(1)} ${y(chance(m)).toFixed(1)}`,
).join('')
// 곡선 아래를 옅게 칠한다
const AREA = `${LINE}L${x(X_MAX).toFixed(1)} ${y(0)}L${x(0)} ${y(0)}Z`

// 곡선 위에 찍어 읽는 법을 보여 주는 점. 퍼센트는 곡선에서 계산한다
const MARKS = [10, 15].map((m) => ({ m, p: chance(m) }))
const PICK = { m: 19, p: chance(19) } // 연픽이 추천하는 점 (예시)

const pct = (p: number) => `${Math.round(p * 100)}%`

export function ProbabilityCurve() {
  // 넓은 화면에서는 왼쪽 제목 아래, 설명 글의 첫 줄에 맞춰 시작한다 (제목 높이 + 간격 = 63px)
  return (
    <figure className="w-full lg:mt-[63px]">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full"
        role="img"
        aria-label={`걸 마일리지가 많을수록 합격 가능성이 올라가는 예시 곡선. 10점은 ${pct(MARKS[0].p)}, 15점은 ${pct(MARKS[1].p)}, 연픽 추천 ${PICK.m}점은 ${pct(PICK.p)}.`}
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
          <text key={m} x={x(m)} y={y(0) + 22} textAnchor="middle" fontSize="12" fill="var(--color-muted)">
            {m}
          </text>
        ))}

        {/* 축 이름 */}
        <text
          x={(PAD.left + W - PAD.right) / 2}
          y={H - 8}
          textAnchor="middle"
          fontSize="13"
          fontWeight="600"
          fill="var(--color-ink)"
        >
          건 마일리지 (점)
        </text>
        <text
          transform={`translate(16 ${(PAD.top + y(0)) / 2}) rotate(-90)`}
          textAnchor="middle"
          fontSize="13"
          fontWeight="600"
          fill="var(--color-ink)"
        >
          합격 가능성
        </text>
        <text x={W - PAD.right} y={12} textAnchor="end" fontSize="12" fill="var(--color-muted)">
          예시 곡선
        </text>

        <path d={AREA} fill="var(--color-sky)" fillOpacity="0.7" />
        <path d={LINE} fill="none" stroke="var(--color-navy)" strokeWidth="2.5" />

        {/* 읽는 법: 몇 점이면 몇 % */}
        {MARKS.map(({ m, p }) => (
          <g key={m}>
            <circle cx={x(m)} cy={y(p)} r="5" fill="#ffffff" stroke="var(--color-navy)" strokeWidth="2" />
            <text
              x={x(m) - 10}
              y={y(p) - 10}
              textAnchor="end"
              fontSize="13"
              fontWeight="600"
              fill="var(--color-ink)"
            >
              {m}점 → {pct(p)}
            </text>
          </g>
        ))}

        {/* 연픽 추천: 축까지 점선으로 이어 읽게 한다 */}
        <line
          x1={x(PICK.m)}
          x2={x(PICK.m)}
          y1={y(PICK.p)}
          y2={y(0)}
          stroke="var(--color-navy)"
          strokeDasharray="4 4"
        />
        <line
          x1={PAD.left}
          x2={x(PICK.m)}
          y1={y(PICK.p)}
          y2={y(PICK.p)}
          stroke="var(--color-navy)"
          strokeDasharray="4 4"
        />
        <circle cx={x(PICK.m)} cy={y(PICK.p)} r="11" fill="var(--color-lime)" fillOpacity="0.6" />
        <circle cx={x(PICK.m)} cy={y(PICK.p)} r="6" fill="var(--color-navy)" stroke="#ffffff" strokeWidth="2" />
        <g transform={`translate(${x(PICK.m) + 16} ${y(PICK.p) + 10})`}>
          <rect width="150" height="44" rx="10" fill="var(--color-navy)" />
          <text x="12" y="18" fontSize="12" fill="#ffffff" fillOpacity="0.8">
            연픽 추천
          </text>
          <text x="12" y="35" fontSize="14" fontWeight="700" fill="#ffffff">
            {PICK.m}점 걸면 {pct(PICK.p)}
          </text>
        </g>
      </svg>
    </figure>
  )
}
