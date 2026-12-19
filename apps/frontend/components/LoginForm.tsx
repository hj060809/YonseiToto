'use client'

import { useMutation } from '@apollo/client/react'
import { useRouter } from 'next/navigation'
import { useState } from 'react'
import { CODE_LENGTH, EmailCodeField, useEmailCode } from '@/components/EmailCodeField'
import { EmailField, isValidLocalPart } from '@/components/EmailField'
import { LOG_IN } from '@/graphql/client/auth/mutations'
import { errorCode, errorMessage } from '@/libs/graphqlError'

export function LoginForm({ next }: { next: string }) {
  const [localPart, setLocalPart] = useState('')
  const [touched, setTouched] = useState(false)
  const [serverError, setServerError] = useState<string | null>(null)
  const [code, setCode] = useState('')
  const email = useEmailCode('log_in', setServerError)
  const router = useRouter()
  const [logIn, { loading }] = useMutation(LOG_IN, {
    refetchQueries: ['Me'],
    awaitRefetchQueries: true,
  })

  const trimmed = localPart.trim()
  const invalid = trimmed.length > 0 && !isValidLocalPart(trimmed)
  // 인증을 마친 계정은 이메일만으로 로그인한다. 메일 인증 전에 만든 계정만 처음 한 번 코드를 받는다.
  // 코드를 보낸 이메일 그대로일 때만 코드 입력 단계
  const sent = email.sentTo !== null && email.sentTo === trimmed
  const sendCode = () => {
    setServerError(null)
    setCode('')
    email.send(trimmed).catch((error) => setServerError(errorMessage(error)))
  }

  return (
    <form
      className="mt-8"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        setTouched(true)
        if (!trimmed || invalid || loading || email.sending) return
        if (sent && code.length !== CODE_LENGTH) return
        setServerError(null)
        logIn({ variables: { emailId: trimmed, code: sent ? code : null } })
          .then(() => router.replace(next))
          .catch((error) => {
            if (!sent && errorCode(error) === 'EMAIL_NOT_VERIFIED') return sendCode()
            setServerError(errorMessage(error))
          })
      }}
    >
      <EmailField
        value={localPart}
        onChange={(value) => {
          setLocalPart(value)
          setServerError(null)
        }}
        showError={touched && invalid}
        onBlur={() => setTouched(true)}
      />

      {sent && (
        <div className="mt-6">
          <p className="mb-4 rounded-[10px] bg-[#f2f6fb] px-4 py-3 text-[14px] text-navy">
            처음 한 번만 인증하면 돼요!
          </p>
          <EmailCodeField
            emailId={trimmed}
            value={code}
            onChange={(value) => {
              setCode(value)
              setServerError(null)
            }}
            cooldown={email.cooldown}
            sending={email.sending}
            onResend={sendCode}
          />
        </div>
      )}

      <button
        type="submit"
        disabled={!trimmed || loading || email.sending || (sent && code.length !== CODE_LENGTH)}
        className="mt-6 h-13 w-full rounded-full bg-navy text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd]"
      >
        {email.sending ? '인증 코드 보내는 중' : loading ? '로그인하는 중' : '로그인'}
      </button>

      {serverError && (
        <p role="alert" className="mt-3 text-[14px] text-[#c2410c]">
          {serverError}
        </p>
      )}
    </form>
  )
}
