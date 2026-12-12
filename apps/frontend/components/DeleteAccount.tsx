'use client'

import { useApolloClient, useMutation } from '@apollo/client/react'
import { useRouter } from 'next/navigation'
import { useEffect, useId, useState } from 'react'
import { DELETE_ACCOUNT } from '@/graphql/client/auth/mutations'
import { errorMessage } from '@/libs/graphqlError'
import { clearNewTimetable } from '@/libs/newTimetable'
import { AFTER_LOGIN_HREF } from '@/libs/routes'

/** 마이 페이지 '프로필 고치기' 옆 '계정 탈퇴' 버튼. 이메일 아이디를 다시 적어야 지울 수 있다. */
export function DeleteAccount({ email, onDeleted }: { email: string; onDeleted: () => void }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-flex h-10 items-center rounded-full border border-[#f0c9c5] px-5 text-[14px] text-[#b42318] transition-colors hover:border-[#b42318] hover:bg-[#fde8e7]"
      >
        계정 탈퇴
      </button>
      {open && <Dialog email={email} onClose={() => setOpen(false)} onDeleted={onDeleted} />}
    </>
  )
}

function Dialog({ email, onClose, onDeleted }: { email: string; onClose: () => void; onDeleted: () => void }) {
  const router = useRouter()
  const client = useApolloClient()
  const inputId = useId()
  const emailId = email.split('@')[0]
  const [typed, setTyped] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [remove, { loading }] = useMutation(DELETE_ACCOUNT)
  const matches = typed.trim().toLowerCase() === emailId

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !loading && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [loading, onClose])

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onClick={(e) => e.target === e.currentTarget && !loading && onClose()}
    >
      <form
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${inputId}-title`}
        className="w-full max-w-[440px] rounded-[16px] bg-white p-6 shadow-xl"
        onSubmit={(e) => {
          e.preventDefault()
          if (!matches || loading) return
          setError(null)
          remove({ variables: { emailId: typed.trim() } })
            .then(async () => {
              onDeleted()
              clearNewTimetable()
              router.replace(AFTER_LOGIN_HREF)
              await client.resetStore()
            })
            .catch((err) => setError(errorMessage(err)))
        }}
      >
        <h2 id={`${inputId}-title`} className="text-[18px] font-bold text-ink">
          계정을 탈퇴할까요?
        </h2>
        <p className="mt-3 text-[14px] leading-[1.6] text-ink">아래 기록이 모두 지워지고, 되돌릴 수 없어요.</p>
        <ul className="mt-2 list-disc pl-5 text-[13px] leading-[1.7] text-muted">
          <li>계정과 내 정보 (학과, 학번, 학년, 마일리지 총량, 이중전공, 부전공)</li>
          <li>이번 학기 정보, 고른 과목·영역, 시간·우선순위 설정</li>
          <li>저장한 시간표와 배분한 마일리지</li>
          <li>로그인 기록과 메일 인증 코드 (모든 기기에서 로그아웃돼요)</li>
        </ul>
        <label htmlFor={inputId} className="mt-5 block text-[13px] text-ink">
          확인을 위해 이메일 아이디 <strong className="font-semibold">{emailId}</strong> 를 적어 주세요.
        </label>
        <input
          id={inputId}
          value={typed}
          onChange={(e) => {
            setTyped(e.target.value)
            setError(null)
          }}
          autoComplete="off"
          autoFocus
          className="mt-2 h-11 w-full rounded-[10px] border border-[#d9dfe8] px-3 text-[15px] text-ink outline-none focus:border-[#b42318]"
        />
        {error && (
          <p role="alert" className="mt-2 text-[13px] text-[#c2410c]">
            {error}
          </p>
        )}
        <div className="mt-5 flex gap-2">
          <button
            type="button"
            disabled={loading}
            onClick={onClose}
            className="h-11 flex-1 rounded-full border border-[#d9dfe8] text-[14px] text-ink hover:border-navy"
          >
            취소
          </button>
          <button
            type="submit"
            disabled={!matches || loading}
            className="h-11 flex-1 rounded-full bg-[#b42318] text-[14px] font-semibold text-white hover:bg-[#912018] disabled:cursor-not-allowed disabled:bg-[#e8b4b0]"
          >
            {loading ? '지우는 중' : '탈퇴하기'}
          </button>
        </div>
      </form>
    </div>
  )
}
