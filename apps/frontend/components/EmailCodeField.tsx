'use client'

import { useApolloClient, useMutation } from '@apollo/client/react'
import { useEffect, useId, useRef, useState } from 'react'
import { DOMAIN } from '@/components/EmailField'
import { REQUEST_EMAIL_CODE } from '@/graphql/client/auth/mutations'
import { EMAIL_CODE_BOUNCED } from '@/graphql/client/auth/queries'

// 서버의 RESEND_SECONDS 와 같다 (apps/backend/libs/auth/email_code.py)
const RESEND_SECONDS = 60
export const CODE_LENGTH = 6

/**
 * 메일 인증 코드 보내기. sentTo 는 코드를 보낸 이메일 앞부분 (아직 안 보냈으면 null).
 * 이메일을 바꾸면 reset 으로 처음부터 다시 받게 한다.
 * 보낸 메일이 '없는 주소' 로 되돌아오면 (아이디 오타) 보낸 적 없던 상태로 돌리고 onBounced 로 알린다.
 */
export function useEmailCode(purpose: 'sign_up' | 'log_in', onBounced: (message: string) => void) {
  const [sentTo, setSentTo] = useState<string | null>(null)
  const [sentAt, setSentAt] = useState(0)
  const [now, setNow] = useState(() => Date.now())
  const [requestCode, { loading }] = useMutation(REQUEST_EMAIL_CODE)
  const client = useApolloClient()
  // 반송 확인 답이 왔을 때 아직 그 이메일로 코드 입력 중인지 보려고
  const current = useRef<string | null>(null)

  useEffect(() => {
    if (!sentTo) return
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [sentTo])

  const reset = () => {
    current.current = null
    setSentTo(null)
  }

  const checkBounce = (emailId: string) =>
    client
      .query({ query: EMAIL_CODE_BOUNCED, variables: { emailId }, fetchPolicy: 'no-cache' })
      .then(({ data }) => {
        if (!data?.emailCodeBounced || current.current !== emailId) return
        reset()
        onBounced(`${emailId}${DOMAIN} 은 없는 주소라 메일이 되돌아왔어요. 아이디를 다시 확인해 주세요.`)
      })
      // 확인하지 못하면 코드 입력은 그대로 둔다
      .catch(() => {})

  const send = (emailId: string) =>
    requestCode({ variables: { emailId, purpose } }).then(() => {
      current.current = emailId
      setSentTo(emailId)
      setSentAt(Date.now())
      setNow(Date.now())
      checkBounce(emailId)
    })

  return {
    sentTo,
    sending: loading,
    cooldown: sentTo ? Math.max(0, RESEND_SECONDS - Math.floor((now - sentAt) / 1000)) : 0,
    send,
    reset,
  }
}

/** 메일로 받은 6자리 코드 입력칸과 다시 받기 */
export function EmailCodeField({
  emailId,
  value,
  onChange,
  cooldown,
  sending,
  onResend,
}: {
  emailId: string
  value: string
  onChange: (value: string) => void
  cooldown: number
  sending: boolean
  onResend: () => void
}) {
  const inputId = useId()
  return (
    <div>
      <label htmlFor={inputId} className="text-[14px] font-semibold text-ink">
        인증 코드
      </label>
      <p className="mt-1 text-[14px] leading-[1.6] text-ink">
        <span className="font-semibold text-navy">
          {emailId}
          {DOMAIN}
        </span>{' '}
        로 보낸 <span className="font-semibold">6자리 숫자</span>를 적어 주세요.
      </p>
      <ul className="mt-1.5 list-disc space-y-0.5 pl-5 text-[13px] leading-[1.6] text-muted marker:text-[#a0a8b6]">
        <li>
          <strong className="font-semibold text-ink">10분</strong> 안에 입력해야 해요.
        </li>
        <li>
          메일이 안 보이면 <strong className="font-semibold text-ink">스팸함</strong>도 확인해 주세요.
        </li>
        <li>
          아이디가 틀려 메일이 되돌아오면 <strong className="font-semibold text-ink">20초 안에</strong> 알려
          드려요.
        </li>
      </ul>
      <div className="mt-2 flex items-center gap-2">
        <input
          id={inputId}
          // biome-ignore lint/a11y/noAutofocus: 코드를 보낸 직후 바로 적게
          autoFocus
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={CODE_LENGTH}
          placeholder="000000"
          value={value}
          onChange={(e) => onChange(e.target.value.replace(/\D/g, '').slice(0, CODE_LENGTH))}
          className="h-13 min-w-0 flex-1 rounded-[10px] border border-[#d9dfe8] bg-white px-4 text-[18px] tracking-[0.3em] text-ink tabular-nums outline-none focus:border-navy placeholder:text-[#c5cfdd]"
        />
        <button
          type="button"
          disabled={cooldown > 0 || sending}
          onClick={onResend}
          className="h-13 shrink-0 rounded-[10px] border border-line px-4 text-[14px] font-semibold text-ink hover:border-navy disabled:cursor-not-allowed disabled:text-muted disabled:hover:border-line"
        >
          {sending ? '보내는 중' : cooldown > 0 ? `다시 받기 ${cooldown}초` : '다시 받기'}
        </button>
      </div>
    </div>
  )
}
