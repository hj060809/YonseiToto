// 시간표 후보 화면과 시간표 고치기 화면이 같이 쓰는 것

export type Slot = { day: number; period: number }
export type GridCourse = { courseCodeId: number; division: number; title: string; times: Slot[] }

export const DAYS = ['월', '화', '수', '목', '금', '토']

// 과목마다 다른 색. 남색 UI 에 맞춘 옅은 바탕 + 진한 글자 + 왼쪽 띠
export const COLORS = [
  'bg-[#dbe7f7] text-[#0b3a75] border-[#2f6fc4]',
  'bg-[#dcf0e5] text-[#1d5b3f] border-[#2f9467]',
  'bg-[#fde6d4] text-[#8a3a0b] border-[#e07a32]',
  'bg-[#ebe3f8] text-[#4b2a83] border-[#7c55c7]',
  'bg-[#fbe2e8] text-[#8a1f3b] border-[#d24a6c]',
  'bg-[#fff2c7] text-[#6b5200] border-[#d1a300]',
  'bg-[#dff2f8] text-[#0e5566] border-[#2a9bb6]',
  'bg-[#efe9e1] text-[#5a4a33] border-[#a08560]',
]

export const colorMap =(courses: { courseCodeId: number }[]) =>
  new Map(courses.map((c, i) => [c.courseCodeId, COLORS[i % COLORS.length]]))

const SOURCE_LABEL: Record<string, string> = {
  required: '꼭',
  wanted: '듣고 싶음',
  optional: '되면 좋음',
  area: '영역',
  filler: '연픽 추천',
  manual: '직접 넣음',
}

export function SourceBadge({ source }: { source: string }) {
  return (
    <span
      className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
        source === 'filler'
          ? 'border border-dashed border-[#a0a8b6] text-muted'
          : source === 'required'
            ? 'bg-navy text-white'
            : source === 'manual'
              ? 'bg-[#f1f4f8] text-ink'
              : 'bg-[#e8eef7] text-navy'
      }`}
    >
      {SOURCE_LABEL[source] ?? source}
    </span>
  )
}

/** "월 3-4, 수 3" 처럼 강의 시간을 짧게 */
export function slotText(times: Slot[]): string {
  if (!times.length) return '시간 미정'
  const byDay = new Map<number, number[]>()
  for (const t of times) byDay.set(t.day, [...(byDay.get(t.day) ?? []), t.period])
  return [...byDay.entries()]
    .sort(([a], [b]) => a - b)
    .map(([day, ps]) => {
      const s = [...ps].sort((a, b) => a - b)
      const first = s[0]
      const last = s[s.length - 1]
      return `${DAYS[day]} ${first === last ? first : `${first}-${last}`}`
    })
    .join(', ')
}

const key = (t: Slot) => t.day * 100 + t.period

/** 두 시간 목록이 겹치는가 */
export const overlaps = (a: Slot[], b: Slot[]) => {
  const set = new Set(a.map(key))
  return b.some((t) => set.has(key(t)))
}

/** 같은 요일의 이어지는 교시를 한 덩어리로 */
function blocksOf<T extends { times: Slot[] }>(c: T) {
  const out: { course: T; day: number; start: number; length: number }[] = []
  const byDay = new Map<number, number[]>()
  for (const t of c.times) byDay.set(t.day, [...(byDay.get(t.day) ?? []), t.period])
  for (const [day, periods] of byDay) {
    const sorted = [...periods].sort((a, b) => a - b)
    let start = sorted[0]
    let prev = start
    for (const p of [...sorted.slice(1), Number.POSITIVE_INFINITY]) {
      if (p !== prev + 1) {
        out.push({ course: c, day, start, length: prev - start + 1 })
        start = p
      }
      prev = p
    }
  }
  return out
}

/**
 * 주간 시간표. 이어지는 교시는 한 덩어리로 그린다.
 * preview 는 넣어 보기 전 미리 보는 분반 (점선). 겹치는 칸은 빨갛게.
 * onSelect 가 있으면 과목 덩어리를 누를 수 있다.
 * render 를 주면 칸 안에 과목 이름 대신 그것을 그린다 (length: 이어지는 교시 수).
 */
export function WeekGrid<T extends GridCourse>({
  courses,
  color,
  preview,
  selected,
  onSelect,
  rowHeight = '1.9rem',
  render,
}: {
  courses: T[]
  color: Map<number, string>
  preview?: GridCourse | null
  selected?: number | null
  onSelect?: (course: T) => void
  rowHeight?: string
  render?: (course: T, length: number) => React.ReactNode
}) {
  const slots = [...courses.flatMap((c) => c.times), ...(preview?.times ?? [])]
  const days = slots.some((t) => t.day === 5) ? 6 : 5
  const last = Math.max(9, ...slots.map((t) => t.period))
  const blocks = courses.flatMap((c) => blocksOf(c))
  const ghost = preview ? blocksOf(preview) : []
  const taken = new Set(courses.filter((c) => c.courseCodeId !== preview?.courseCodeId).flatMap((c) => c.times.map(key)))

  return (
    <div
      className="grid gap-[2px]"
      style={{
        gridTemplateColumns: `2.5rem repeat(${days}, minmax(0, 1fr))`,
        gridTemplateRows: `auto repeat(${last}, minmax(${rowHeight}, auto))`,
      }}
    >
      <span />
      {DAYS.slice(0, days).map((d, i) => (
        <span
          key={d}
          className="pb-1 text-center text-[13px] font-semibold text-ink"
          style={{ gridColumn: i + 2, gridRow: 1 }}
        >
          {d}
        </span>
      ))}
      {Array.from({ length: last }, (_, i) => i + 1).map((period) => (
        <span
          key={`h-${period}`}
          className="pr-1.5 pt-0.5 text-right text-[11px] text-muted tabular-nums"
          style={{ gridColumn: 1, gridRow: period + 1 }}
        >
          {period + 8}시
        </span>
      ))}
      {Array.from({ length: last }, (_, i) => i + 1).flatMap((period) =>
        Array.from({ length: days }, (_, day) => (
          <span
            key={`c-${day}-${period}`}
            className="rounded-[6px] bg-[#f5f7fa]"
            style={{ gridColumn: day + 2, gridRow: period + 1 }}
          />
        )),
      )}
      {blocks.map((b) => {
        const dim = preview && b.course.courseCodeId === preview.courseCodeId
        const active = selected === b.course.courseCodeId
        const cls = `z-10 overflow-hidden rounded-[6px] border-l-4 px-1.5 py-0.5 text-left text-[11px] leading-[1.25] sm:text-[12px] ${color.get(b.course.courseCodeId)} ${
          dim ? 'opacity-30' : ''
        } ${active ? 'ring-2 ring-navy ring-offset-1' : ''}`
        const style = { gridColumn: b.day + 2, gridRow: `${b.start + 1} / span ${b.length}` }
        const label = render ? (
          render(b.course, b.length)
        ) : (
          <span className="line-clamp-2 font-semibold">{b.course.title}</span>
        )
        return onSelect ? (
          <button
            type="button"
            key={`${b.course.courseCodeId}-${b.day}-${b.start}`}
            title={`${b.course.title} ${b.course.division}분반`}
            onClick={() => onSelect(b.course)}
            className={`${cls} cursor-pointer hover:brightness-95`}
            style={style}
          >
            {label}
          </button>
        ) : (
          <span
            key={`${b.course.courseCodeId}-${b.day}-${b.start}`}
            title={`${b.course.title} ${b.course.division}분반`}
            className={cls}
            style={style}
          >
            {label}
          </span>
        )
      })}
      {ghost.map((b) => {
        const clash = Array.from({ length: b.length }, (_, i) => key({ day: b.day, period: b.start + i })).some(
          (k) => taken.has(k),
        )
        return (
          <span
            key={`p-${b.day}-${b.start}`}
            className={`pointer-events-none z-20 overflow-hidden rounded-[6px] border-2 border-dashed px-1.5 py-0.5 text-[11px] font-semibold leading-[1.25] sm:text-[12px] ${
              clash ? 'border-[#d92d20] bg-[#fde8e7]/90 text-[#b42318]' : 'border-navy bg-white/85 text-navy'
            }`}
            style={{ gridColumn: b.day + 2, gridRow: `${b.start + 1} / span ${b.length}` }}
          >
            <span className="line-clamp-2">{clash ? '겹침' : b.course.title}</span>
          </span>
        )
      })}
    </div>
  )
}

/** 한눈에 보이는 특징: 공강 요일, 주 며칠, 9시 수업, 가장 긴 연속 수업. */
export function highlights(courses: { times: Slot[] }[]): string[] {
  const slots = courses.flatMap((x) => x.times)
  const used = new Set(slots.map((t) => t.day))
  const free = [0, 1, 2, 3, 4].filter((d) => !used.has(d))
  const tags: string[] = []
  if (free.length) tags.push(`${free.map((d) => DAYS[d]).join('·')} 공강`)
  tags.push(`주 ${used.size}일`)
  if (!slots.some((t) => t.period === 1)) tags.push('9시 수업 없음')
  let longest = 0
  for (const day of used) {
    const ps = new Set(slots.filter((t) => t.day === day).map((t) => t.period))
    let run = 0
    for (let p = 1; p <= 12; p++) {
      run = ps.has(p) ? run + 1 : 0
      longest = Math.max(longest, run)
    }
  }
  if (longest >= 4) tags.push(`최대 ${longest}시간 연속`)
  return tags
}
