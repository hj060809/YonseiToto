'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import { useRouter } from 'next/navigation'
import { useId, useState } from 'react'
import { DepartmentPicker } from '@/components/DepartmentPicker'
import { CODE_LENGTH, EmailCodeField, useEmailCode } from '@/components/EmailCodeField'
import { EmailField, isValidLocalPart } from '@/components/EmailField'
import { GradeRadio } from '@/components/GradeRadio'
import { GraduateRadio } from '@/components/GraduateRadio'
import { SIGN_UP } from '@/graphql/client/auth/mutations'
import { COLLEGES, MILEAGE_BUDGET } from '@/graphql/client/catalog/queries'
import { errorMessage } from '@/libs/graphqlError'

// 학번 고르기: 올해 다음 해 입학생(가입이 입학 전에 열리므로)부터 2015학번까지
const NEXT_YEAR = new Date().getFullYear() + 1
const ADMISSION_YEARS = Array.from({ length: NEXT_YEAR - 2015 + 1 }, (_, i) => NEXT_YEAR - i)
// 마일리지 총량 입력: 숫자 1~3자리
export const BUDGET_TEXT = /^\d{1,3}$/

export function SignupForm({ next }: { next: string }) {
  const [localPart, setLocalPart] = useState('')
  const [emailTouched, setEmailTouched] = useState(false)
  const [major, setMajor] = useState<string[]>([])
  const [admissionYear, setAdmissionYear] = useState<number | null>(null)
  const [grade, setGrade] = useState<number | null>(null)
  const [isGraduate, setIsGraduate] = useState<boolean | null>(null)
  const [doubleMajors, setDoubleMajors] = useState<string[]>([])
  const [minors, setMinors] = useState<string[]>([])
  const [serverError, setServerError] = useState<string | null>(null)
  const [code, setCode] = useState('')
  const email = useEmailCode('sign_up', setServerError)
  const router = useRouter()
  const [signUp, { loading: submitting }] = useMutation(SIGN_UP, {
    refetchQueries: ['Me'],
    awaitRefetchQueries: true,
  })

  const colleges = useQuery(COLLEGES)
  const collegeList = colleges.data?.colleges ?? []

  const departmentId = major[0]
  const budget = useQuery(
    MILEAGE_BUDGET,
    departmentId && admissionYear && grade
      ? { variables: { departmentId, admissionYear, grade } }
      : skipToken,
  )

  // 마일리지 총량: 편람 기준으로 채우고, 학생이 고칠 수 있다.
  // 고친 값은 그때의 학과, 학번, 학년에만 붙는다. 셋 중 하나를 바꾸면 다시 편람 기준으로 채운다.
  const computed = budget.data?.mileageBudget?.budget ?? null
  const budgetKey = `${departmentId}-${admissionYear}-${grade}`
  const [edited, setEdited] = useState<{ key: string; value: string } | null>(null)
  const budgetText =
    edited?.key === budgetKey ? edited.value : computed != null ? String(computed) : ''
  const budgetValue = BUDGET_TEXT.test(budgetText) ? Number(budgetText) : null
  const budgetEdited = edited?.key === budgetKey && budgetValue !== computed

  const trimmed = localPart.trim()
  const emailInvalid = trimmed.length > 0 && !isValidLocalPart(trimmed)
  const ready =
    trimmed !== '' && !emailInvalid && departmentId && admissionYear && grade && budgetValue
  // 코드를 보낸 이메일 그대로일 때만 코드 입력 단계
  const sent = email.sentTo !== null && email.sentTo === trimmed
  const sendCode = () => {
    setServerError(null)
    setCode('')
    email.send(trimmed).catch((error) => setServerError(errorMessage(error)))
  }

  return (
    <form
      className="mt-8 flex flex-col gap-8"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        setEmailTouched(true)
        if (!ready || submitting || email.sending) return
        if (!sent) return sendCode()
        if (code.length !== CODE_LENGTH) return
        setServerError(null)
        signUp({
          variables: {
            code,
            input: {
              emailId: trimmed,
              departmentId,
              admissionYear,
              grade,
              isGraduate,
              mileageBudget: budgetValue,
              doubleMajorIds: doubleMajors,
              minorIds: minors,
            },
          },
        })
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
        showError={emailTouched && emailInvalid}
        onBlur={() => setEmailTouched(true)}
      />

      <section className="flex flex-col gap-6 border-t border-line pt-8">
        <div>
          <h2 className="text-[18px] font-bold text-ink">내 정보</h2>
          <p className="mt-1 text-[14px] leading-[1.6] text-muted">
            한 번만 적으면 돼요. 학년은 학기마다 바꿀 수 있어요.
          </p>
        </div>

        {colleges.error ? (
          <p className="text-[14px] text-[#c2410c]">
            학과 목록을 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요.
          </p>
        ) : (
          <DepartmentPicker
            label="소속 학과"
            colleges={collegeList}
            value={major}
            onChange={setMajor}
            exclude={[...doubleMajors, ...minors]}
            placeholder={colleges.loading ? '학과 목록을 불러오는 중' : '학과 이름으로 찾기'}
          />
        )}

        <div className="grid grid-cols-1 gap-6 sm:grid-cols-[1fr_1.4fr]">
          <AdmissionYearSelect value={admissionYear} onChange={setAdmissionYear} />
          <GradeRadio value={grade} onChange={setGrade} />
        </div>

        <GraduateRadio value={isGraduate} onChange={setIsGraduate} />

        <BudgetLine
          waiting={!departmentId || !admissionYear || !grade}
          loading={budget.loading}
          failed={budget.error !== undefined}
          result={budget.data?.mileageBudget ?? null}
          value={budgetText}
          onChange={(value) => setEdited({ key: budgetKey, value: value.replace(/\D/g, '') })}
          edited={budgetEdited}
          onReset={() => setEdited(null)}
        />

        {!colleges.error && (
          <>
            <DepartmentPicker
              label="이중전공 (선택)"
              hint="없으면 비워 두세요."
              colleges={collegeList}
              value={doubleMajors}
              onChange={setDoubleMajors}
              multiple
              exclude={[...major, ...minors]}
            />
            <DepartmentPicker
              label="부전공 (선택)"
              colleges={collegeList}
              value={minors}
              onChange={setMinors}
              multiple
              exclude={[...major, ...doubleMajors]}
            />
          </>
        )}
      </section>

      {sent && (
        <section className="border-t border-line pt-8">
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
        </section>
      )}

      <button
        type="submit"
        disabled={!ready || submitting || email.sending || (sent && code.length !== CODE_LENGTH)}
        className="h-13 w-full rounded-full bg-navy text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd]"
      >
        {!sent ? (email.sending ? '인증 코드 보내는 중' : '인증 코드 받기') : submitting ? '가입하는 중' : '가입하기'}
      </button>

      {serverError && (
        <p role="alert" className="-mt-5 text-[14px] text-[#c2410c]">
          {serverError}
        </p>
      )}
    </form>
  )
}

export function AdmissionYearSelect({
  value,
  onChange,
}: {
  value: number | null
  onChange: (year: number) => void
}) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="block text-[14px] font-semibold text-ink">
        학번
      </label>
      <select
        id={id}
        value={value ?? ''}
        onChange={(e) => onChange(Number(e.target.value))}
        className={`mt-2 h-13 w-full rounded-[10px] border border-[#d9dfe8] bg-white px-4 text-[16px] outline-none transition-colors focus:border-navy ${
          value ? 'text-ink' : 'text-[#a0a8b6]'
        }`}
      >
        <option value="" disabled>
          입학 연도
        </option>
        {ADMISSION_YEARS.map((year) => (
          <option key={year} value={year} className="text-ink">
            {String(year).slice(2)}학번
          </option>
        ))}
      </select>
    </div>
  )
}

export function BudgetLine({
  waiting,
  loading,
  failed,
  result,
  value,
  onChange,
  edited,
  onReset,
}: {
  waiting: boolean
  loading: boolean
  failed: boolean
  result: { budget?: number | null; reason: string; source?: string | null } | null
  value: string
  onChange: (value: string) => void
  edited: boolean
  onReset: () => void
}) {
  const inputId = useId()
  const noteId = useId()

  let text = '학과, 학번, 학년을 고르면 수강편람 기준으로 채워요.'
  if (!waiting && loading) text = '계산하는 중이에요.'
  else if (!waiting && failed) text = '계산하지 못했어요. 총량을 직접 적어 주세요.'
  else if (!waiting && result) text = result.reason

  let ask: string | null = null
  if (!waiting && !loading) {
    if (edited) ask = '직접 고친 값이에요.'
    else if (result?.budget != null) ask = '맞나요? 다르면 숫자를 고쳐 주세요.'
    else ask = '총량을 직접 적어 주세요.'
  }

  return (
    <div className="flex items-start gap-5 border-y border-line py-5">
      <div className="w-[96px] shrink-0">
        <label htmlFor={inputId} className="block text-[13px] font-semibold text-muted">
          마일리지 총량
        </label>
        <input
          id={inputId}
          type="text"
          inputMode="numeric"
          maxLength={3}
          disabled={waiting}
          value={value}
          placeholder="–"
          onChange={(e) => onChange(e.target.value)}
          aria-describedby={noteId}
          className={`mt-2 h-13 w-full rounded-[10px] border bg-white text-center text-[26px] font-bold tracking-[-0.02em] tabular-nums text-navy outline-none transition-colors placeholder:text-[#c5cfdd] focus:border-navy disabled:bg-[#f6f8fb] ${
            edited ? 'border-navy' : 'border-[#d9dfe8]'
          }`}
        />
      </div>
      <div id={noteId} aria-live="polite" className="pt-6 text-[14px] leading-[1.6]">
        <p className="text-ink">{text}</p>
        {!waiting && result?.source && (
          <p className="mt-1 text-[13px] text-muted">기준: {result.source}</p>
        )}
        {ask && (
          <p className="mt-1 text-[13px] text-muted">
            {ask}
            {edited && result?.budget != null && (
              <button
                type="button"
                onClick={onReset}
                className="ml-2 font-medium text-navy underline underline-offset-2"
              >
                편람 기준 {result.budget} 되돌리기
              </button>
            )}
          </p>
        )}
      </div>
    </div>
  )
}
