'use client'

import { useId, useMemo, useRef, useState } from 'react'
import type { CollegesQuery } from '@/__generated__/graphql'

export type College = CollegesQuery['colleges'][number]
export type Department = College['departments'][number]

// 띄어쓰기와 대소문자를 무시하고 찾는다. "기계 공학" 도 "기계공학부" 에 걸린다
const normalize = (s: string) => s.replace(/\s+/g, '').toLowerCase()

/**
 * 학과를 이름이나 단과대학 이름으로 찾아 고르는 입력칸.
 * 아무것도 치지 않으면 단과대학별 전체 목록을 보여 준다.
 * multiple 이면 여러 개를 고를 수 있고, 아니면 하나만 고른다.
 */
export function DepartmentPicker({
  label,
  hint,
  colleges,
  value,
  onChange,
  multiple = false,
  exclude = [],
  placeholder = '학과 이름으로 찾기',
}: {
  label: string
  hint?: string
  colleges: College[]
  value: string[]
  onChange: (ids: string[]) => void
  multiple?: boolean
  exclude?: string[]
  placeholder?: string
}) {
  const inputId = useId()
  const listId = useId()
  const hintId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)

  const byId = useMemo(() => {
    const map = new Map<string, { dept: Department; college: College }>()
    for (const college of colleges)
      for (const dept of college.departments) map.set(dept.id, { dept, college })
    return map
  }, [colleges])

  // 검색 결과: 단과대학 묶음 그대로, 고른 것과 제외할 것은 뺀다
  const groups = useMemo(() => {
    const q = normalize(query)
    const hidden = new Set([...value, ...exclude])
    return colleges
      .map((college) => {
        const collegeHit = q !== '' && normalize(college.name).includes(q)
        const departments = college.departments.filter(
          (d) => !hidden.has(d.id) && (q === '' || collegeHit || normalize(d.name).includes(q)),
        )
        return { college, departments }
      })
      .filter((g) => g.departments.length > 0)
  }, [colleges, query, value, exclude])

  const flat = groups.flatMap((g) => g.departments)
  const activeIndex = Math.min(active, Math.max(flat.length - 1, 0))

  const choose = (dept: Department) => {
    onChange(multiple ? [...value, dept.id] : [dept.id])
    setQuery('')
    setActive(0)
    if (!multiple) setOpen(false)
    inputRef.current?.focus()
  }

  const remove = (id: string) => onChange(value.filter((v) => v !== id))

  const selected = value.map((id) => byId.get(id)).filter((x) => x !== undefined)
  const showInput = multiple || selected.length === 0

  return (
    <div>
      <label htmlFor={inputId} className="text-[14px] font-semibold text-ink">
        {label}
      </label>
      {hint && (
        <p id={hintId} className="mt-1 text-[13px] text-muted">
          {hint}
        </p>
      )}

      {selected.length > 0 && (
        <ul className="mt-2 flex flex-col gap-2">
          {selected.map(({ dept, college }) => (
            <li
              key={dept.id}
              className="flex h-13 items-center justify-between rounded-[10px] border border-navy bg-white pl-4 pr-2"
            >
              <span className="min-w-0 truncate text-[16px] text-ink">
                {dept.name}
                <span className="ml-2 text-[13px] text-muted">{college.name}</span>
              </span>
              <button
                type="button"
                onClick={() => remove(dept.id)}
                className="shrink-0 rounded-full px-3 py-1.5 text-[13px] font-medium text-muted transition-colors hover:bg-sky hover:text-navy"
              >
                {multiple ? '빼기' : '바꾸기'}
              </button>
            </li>
          ))}
        </ul>
      )}

      {showInput && (
        <div className="relative mt-2">
          <input
            ref={inputRef}
            id={inputId}
            type="text"
            role="combobox"
            autoComplete="off"
            spellCheck={false}
            aria-expanded={open}
            aria-controls={listId}
            aria-autocomplete="list"
            aria-describedby={hint ? hintId : undefined}
            aria-activedescendant={open && flat[activeIndex] ? `${listId}-${flat[activeIndex].id}` : undefined}
            placeholder={selected.length > 0 ? '하나 더 찾기' : placeholder}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setActive(0)
              setOpen(true)
            }}
            onFocus={() => setOpen(true)}
            onBlur={() => setOpen(false)}
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown') {
                e.preventDefault()
                setOpen(true)
                setActive(Math.min(activeIndex + 1, flat.length - 1))
              } else if (e.key === 'ArrowUp') {
                e.preventDefault()
                setActive(Math.max(activeIndex - 1, 0))
              } else if (e.key === 'Enter' && open && flat[activeIndex]) {
                e.preventDefault()
                choose(flat[activeIndex])
              } else if (e.key === 'Escape') {
                setOpen(false)
              }
            }}
            className="h-13 w-full rounded-[10px] border border-[#d9dfe8] bg-white px-4 text-[16px] text-ink outline-none transition-colors placeholder:text-[#a0a8b6] focus:border-navy"
          />

          {open && (
            <ul
              id={listId}
              role="listbox"
              aria-label={label}
              // 목록을 누를 때 입력칸 blur 로 목록이 먼저 닫히지 않게 한다
              onMouseDown={(e) => e.preventDefault()}
              className="absolute inset-x-0 top-[calc(100%+6px)] z-20 max-h-[320px] overflow-y-auto rounded-[10px] border border-line bg-white py-2"
            >
              {groups.length === 0 && (
                <li className="px-4 py-3 text-[14px] text-muted">맞는 학과가 없어요.</li>
              )}
              {groups.map(({ college, departments }) => (
                <li key={college.id} role="presentation">
                  <p className="px-4 pb-1 pt-3 text-[12px] font-semibold text-muted first:pt-1">
                    {college.name}
                  </p>
                  <ul role="presentation">
                    {departments.map((dept) => {
                      const isActive = flat[activeIndex]?.id === dept.id
                      return (
                        <li
                          key={dept.id}
                          id={`${listId}-${dept.id}`}
                          role="option"
                          aria-selected={isActive}
                          onClick={() => choose(dept)}
                          onMouseEnter={() => setActive(flat.indexOf(dept))}
                          className={`cursor-pointer px-4 py-2.5 text-[15px] text-ink ${
                            isActive ? 'bg-sky' : ''
                          }`}
                        >
                          {dept.name}
                        </li>
                      )
                    })}
                  </ul>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
