'use client'

import { useId, useState } from 'react'

const DOMAIN = '@yonsei.ac.kr'
// 이메일 앞부분: 영문, 숫자, 점, 밑줄, 하이픈
const LOCAL_PART = /^[A-Za-z0-9._-]+$/

export function LoginForm() {
  const inputId = useId()
  const errorId = useId()
  const [localPart, setLocalPart] = useState('')
  const [touched, setTouched] = useState(false)

  const trimmed = localPart.trim()
  const invalid = trimmed.length > 0 && !LOCAL_PART.test(trimmed)
  const showError = touched && invalid

  return (
    <form
      className="mt-10"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        setTouched(true)
        if (!trimmed || invalid) return
        // TODO: Supabase Auth 매직 링크 발송 연결
      }}
    >
      <label htmlFor={inputId} className="text-[14px] font-semibold text-ink">
        연세 이메일
      </label>

      <div
        className={`mt-2 flex h-13 items-center rounded-[10px] border bg-white transition-colors focus-within:border-navy ${
          showError ? 'border-[#c2410c]' : 'border-[#d9dfe8]'
        }`}
      >
        <input
          id={inputId}
          type="text"
          inputMode="email"
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          placeholder="아이디"
          value={localPart}
          onChange={(e) => setLocalPart(e.target.value.replace(/@.*$/, ''))}
          onBlur={() => setTouched(true)}
          aria-invalid={showError}
          aria-describedby={showError ? errorId : undefined}
          className="h-full min-w-0 flex-1 rounded-l-[10px] bg-transparent px-4 text-[16px] text-ink outline-none placeholder:text-[#a0a8b6]"
        />
        <span className="pr-4 text-[16px] text-muted">{DOMAIN}</span>
      </div>

      {showError && (
        <p id={errorId} className="mt-2 text-[13px] text-[#c2410c]">
          아이디에는 영문, 숫자, 점(.), 밑줄(_), 하이픈(-)만 쓸 수 있어요.
        </p>
      )}

      <button
        type="submit"
        disabled={!trimmed}
        className="mt-6 h-13 w-full rounded-full bg-navy text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd]"
      >
        로그인 링크 받기
      </button>
    </form>
  )
}
