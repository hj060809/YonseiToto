'use client'

import { useMutation } from '@apollo/client/react'
import { useRouter } from 'next/navigation'
import { useState } from 'react'
import { EmailField, isValidLocalPart } from '@/components/EmailField'
import { LOG_IN } from '@/graphql/client/auth/mutations'
import { errorMessage } from '@/libs/graphqlError'

export function LoginForm({ next }: { next: string }) {
  const [localPart, setLocalPart] = useState('')
  const [touched, setTouched] = useState(false)
  const [serverError, setServerError] = useState<string | null>(null)
  const router = useRouter()
  const [logIn, { loading }] = useMutation(LOG_IN, {
    refetchQueries: ['Me'],
    awaitRefetchQueries: true,
  })

  const trimmed = localPart.trim()
  const invalid = trimmed.length > 0 && !isValidLocalPart(trimmed)

  return (
    <form
      className="mt-8"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        setTouched(true)
        if (!trimmed || invalid || loading) return
        // TODO: Supabase 를 붙이면 바로 로그인하지 않고 메일 링크를 보낸다
        setServerError(null)
        logIn({ variables: { emailId: trimmed } })
          .then(() => router.replace(next))
          .catch((error) => setServerError(errorMessage(error)))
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

      <button
        type="submit"
        disabled={!trimmed || loading}
        className="mt-6 h-13 w-full rounded-full bg-navy text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd]"
      >
        {loading ? '로그인하는 중' : '로그인'}
      </button>

      {serverError && (
        <p role="alert" className="mt-3 text-[14px] text-[#c2410c]">
          {serverError}
        </p>
      )}
    </form>
  )
}
