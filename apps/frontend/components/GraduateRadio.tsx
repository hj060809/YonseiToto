'use client'

import { useId } from 'react'

/** 이번 학기 졸업·수료 신청. 고른 것을 한 번 더 누르면 비운다 (모름) */
export function GraduateRadio({
  value,
  onChange,
}: {
  value: boolean | null
  onChange: (value: boolean | null) => void
}) {
  const labelId = useId()
  const options: { label: string; value: boolean }[] = [
    { label: '아니요', value: false },
    { label: '예', value: true },
  ]
  return (
    <div>
      <p id={labelId} className="text-[14px] font-semibold text-ink">
        이번 학기 졸업 또는 수료 신청
      </p>
      <div role="radiogroup" aria-labelledby={labelId} className="mt-2 flex h-13 gap-1.5">
        {options.map((o) => {
          const checked = value === o.value
          return (
            <button
              key={o.label}
              type="button"
              role="radio"
              aria-checked={checked}
              // 고른 것을 한 번 더 누르면 비운다
              onClick={() => onChange(checked ? null : o.value)}
              className={`flex-1 rounded-[10px] border text-[16px] transition-colors ${
                checked
                  ? 'border-navy bg-navy font-semibold text-white'
                  : 'border-[#d9dfe8] bg-white text-ink hover:border-navy'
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
