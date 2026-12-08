'use client'

import { useEffect, useRef, useState } from 'react'
import type { PrepareTimetableMutation } from '@/__generated__/graphql'
import { colorMap, highlights, peopleText, sectionCode, SourceBadge, WeekGrid } from '@/components/timetable/shared'

type Candidate = PrepareTimetableMutation['prepareTimetable']['candidates'][number]

const PART_LABELS: Record<string, string> = {
  coverage: '고른 과목',
  admission: '붙을 가능성',
  time: '시간',
  free_day: '공강',
  location: '위치',
  rating: '학생 선호도',
}

/** 시간표 후보를 한 장씩 크게 넘겨 본다. 위 탭으로 바로 가거나 옆으로 밀어 넘긴다. */
export function TimetableCandidates({
  candidates,
  onPick,
  picking,
  initial = 0,
}: {
  candidates: Candidate[]
  /** 이 안으로 고치기를 누름. index 는 0 부터 */
  onPick?: (index: number) => void
  picking?: boolean
  initial?: number
}) {
  const track = useRef<HTMLDivElement>(null)
  const [index, setIndex] = useState(initial)
  // 처음 보여 줄 안으로 바로 넘긴다 (고치다가 돌아왔을 때)
  useEffect(() => {
    const el = track.current
    if (el && initial) el.scrollTo({ left: initial * el.clientWidth })
  }, [initial])

  const go = (i: number) => {
    const el = track.current
    if (!el) return
    const next = Math.max(0, Math.min(candidates.length - 1, i))
    el.scrollTo({ left: next * el.clientWidth, behavior: 'smooth' })
    setIndex(next)
  }

  return (
    <div>
      <div role="tablist" aria-label="시간표 후보" className="flex gap-2 overflow-x-auto pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {candidates.map((c, i) => (
          <button
            key={key(c)}
            type="button"
            role="tab"
            aria-selected={i === index}
            onClick={() => go(i)}
            className={`shrink-0 rounded-full px-4 py-2 text-[14px] transition-colors ${
              i === index
                ? 'bg-navy font-semibold text-white'
                : 'bg-[#f1f4f8] text-ink hover:bg-[#e4e9f0]'
            }`}
          >
            {i + 1}안 <span className={i === index ? 'text-white/75' : 'text-muted'}>{c.credits}학점</span>
          </button>
        ))}
      </div>

      <div className="relative mt-4">
        <div
          ref={track}
          onScroll={(e) => {
            const el = e.currentTarget
            const i = Math.round(el.scrollLeft / el.clientWidth)
            if (i !== index) setIndex(i)
          }}
          className="flex snap-x snap-mandatory overflow-x-auto scroll-smooth [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        >
          {candidates.map((c, i) => (
            <section
              key={key(c)}
              aria-label={`${i + 1}안`}
              aria-hidden={i !== index}
              className="w-full shrink-0 snap-center px-0.5"
            >
              <Slide index={i} candidate={c} onPick={onPick} picking={picking} />
            </section>
          ))}
        </div>

        <Arrow side="left" disabled={index === 0} onClick={() => go(index - 1)} />
        <Arrow side="right" disabled={index === candidates.length - 1} onClick={() => go(index + 1)} />
      </div>

      <div className="mt-3 flex justify-center gap-1.5" aria-hidden>
        {candidates.map((c, i) => (
          <span
            key={key(c)}
            className={`h-1.5 rounded-full transition-all ${i === index ? 'w-6 bg-navy' : 'w-1.5 bg-[#c5cfdd]'}`}
          />
        ))}
      </div>
    </div>
  )
}

const key = (c: Candidate) => c.courses.map((x) => `${x.courseCodeId}-${x.division}`).join()

function Arrow({
  side,
  disabled,
  onClick,
}: {
  side: 'left' | 'right'
  disabled: boolean
  onClick: () => void
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={side === 'left' ? '이전 안' : '다음 안'}
      className={`absolute top-1/2 hidden size-11 -translate-y-1/2 items-center justify-center rounded-full border border-line bg-white text-[18px] text-ink shadow-md transition-opacity hover:border-navy disabled:pointer-events-none disabled:opacity-0 lg:flex ${
        side === 'left' ? '-left-5' : '-right-5'
      }`}
    >
      {side === 'left' ? '‹' : '›'}
    </button>
  )
}

function Slide({
  index,
  candidate,
  onPick,
  picking,
}: {
  index: number
  candidate: Candidate
  onPick?: (index: number) => void
  picking?: boolean
}) {
  const color = colorMap(candidate.courses)
  const tags = highlights(candidate.courses)
  const picked = candidate.courses.filter((c) => c.source !== 'filler').length

  return (
    <article className="rounded-[20px] border border-line bg-white p-5 shadow-[0_8px_30px_rgba(0,40,90,0.06)] md:px-7 md:py-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-[22px] font-bold tracking-[-0.02em] text-ink">
            <span className="text-navy">{index + 1}안</span> · {candidate.credits}학점 ·{' '}
            {candidate.courses.length}과목
          </h2>
          <p className="mt-0.5 text-[13px] text-muted">
            고른 과목 {picked}개
            {candidate.courses.length > picked && `, 연픽이 채운 과목 ${candidate.courses.length - picked}개`}
          </p>
        </div>
        <ul className="flex flex-wrap gap-1.5">
          {tags.map((t) => (
            <li
              key={t}
              className="rounded-full bg-[#e8eef7] px-3 py-1 text-[13px] font-semibold text-navy"
            >
              {t}
            </li>
          ))}
        </ul>
      </header>

      <div className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-[1.6fr_1fr] lg:gap-8">
        {/* 오른쪽 목록·점수와 높이가 비슷하게 칸을 키운다 */}
        <WeekGrid courses={candidate.courses} color={color} rowHeight="2.6rem" />

        <div className="flex min-w-0 flex-col gap-5">
          {/* 과목이 많아도 카드가 길어지지 않게 목록만 스크롤 */}
          <ul className="flex max-h-[13.5rem] flex-col gap-2 overflow-y-auto pr-2 [scrollbar-width:thin]">
            {candidate.courses.map((c) => (
              <li key={`${c.courseCodeId}-${c.division}`} className="flex items-center gap-2.5">
                <span aria-hidden className={`h-7 w-1.5 shrink-0 rounded-full border-l-[6px] ${color.get(c.courseCodeId)}`} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[14px] font-semibold text-ink">{c.title}</span>
                  <span className="block truncate text-[12px] text-muted">
                    {sectionCode(c)} · {c.credits}학점 · {peopleText(c)}
                  </span>
                </span>
                <SourceBadge source={c.source} />
              </li>
            ))}
          </ul>

          <Parts candidate={candidate} />

          {onPick && (
            <button
              type="button"
              disabled={picking}
              onClick={() => onPick(index)}
              className="mt-auto h-12 w-full rounded-full bg-navy text-[15px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd]"
            >
              이 시간표로 고치기
            </button>
          )}
        </div>
      </div>
    </article>
  )
}

function Parts({ candidate }: { candidate: Candidate }) {
  return (
    <div>
      <p className="text-[13px] font-semibold text-ink">얼마나 잘 맞나</p>
      <ul className="mt-2 flex flex-col gap-1">
        {candidate.parts.map((p) => (
          <li key={p.name} className="flex items-center gap-2 text-[12px]">
            <span className="w-[4.5rem] shrink-0 text-muted">{PART_LABELS[p.name] ?? p.name}</span>
            <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-[#eef1f5]">
              <span
                className="block h-full rounded-full bg-navy"
                style={{ width: `${Math.round(p.value * 100)}%` }}
              />
            </span>
          </li>
        ))}
      </ul>
      {candidate.penalties.length > 0 && (
        <p className="mt-2 text-[12px] text-[#c2410c]">아쉬운 점: {candidate.penalties.join(', ')}</p>
      )}
    </div>
  )
}
