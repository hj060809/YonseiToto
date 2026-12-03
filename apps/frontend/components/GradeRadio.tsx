'use client'

import { useId } from 'react'

// 5 는 '5 이상'. 건축학(5년제)처럼 4년보다 긴 과정이나 초과 학기 학생
const GRADES = [1, 2, 3, 4, 5]
const gradeLabel = (g: number) => (g === 5 ? '5 이상' : String(g))

export function GradeRadio({
  value,
  onChange,
}: {
  value: number | null
  onChange: (grade: number) => void
}) {
  const labelId = useId()
  return (
    <div>
      <p id={labelId} className="text-[14px] font-semibold text-ink">
        이번 학기 학년
      </p>
      <div role="radiogroup" aria-labelledby={labelId} className="mt-2 flex h-13 gap-1.5">
        {GRADES.map((g) => {
          const checked = value === g
          return (
            <button
              key={g}
              type="button"
              role="radio"
              aria-checked={checked}
              onClick={() => onChange(g)}
              className={`${g === 5 ? 'flex-[1.6]' : 'flex-1'} whitespace-nowrap rounded-[10px] border text-[16px] transition-colors ${
                checked
                  ? 'border-navy bg-navy font-semibold text-white'
                  : 'border-[#d9dfe8] bg-white text-ink hover:border-navy'
              }`}
            >
              {gradeLabel(g)}
            </button>
          )
        })}
      </div>
    </div>
  )
}
