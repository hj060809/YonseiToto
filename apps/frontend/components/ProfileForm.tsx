'use client'

import { skipToken, useMutation, useQuery } from '@apollo/client/react'
import { useRouter } from 'next/navigation'
import { useEffect, useState } from 'react'
import type { MeQuery } from '@/__generated__/graphql'
import { DepartmentPicker } from '@/components/DepartmentPicker'
import { GradeRadio } from '@/components/GradeRadio'
import { GraduateRadio } from '@/components/GraduateRadio'
import { AdmissionYearSelect, BUDGET_TEXT, BudgetLine } from '@/components/SignupForm'
import { UPDATE_PROFILE } from '@/graphql/client/auth/mutations'
import { ME } from '@/graphql/client/auth/queries'
import { COLLEGES, MILEAGE_BUDGET } from '@/graphql/client/catalog/queries'
import { errorMessage } from '@/libs/graphqlError'
import { LOGIN_HREF, MY_HREF, PROFILE_HREF } from '@/libs/routes'

type Profile = NonNullable<NonNullable<MeQuery['me']>['profile']>

/** 마이 페이지의 '프로필 고치기': 가입할 때 적은 정보를 고친다 (이메일 제외). */
export function ProfileForm() {
  const router = useRouter()
  const me = useQuery(ME, { fetchPolicy: 'network-only' })
  const user = me.data?.me
  const loggedOut = !me.loading && !user

  useEffect(() => {
    if (loggedOut) router.replace(`${LOGIN_HREF}?next=${encodeURIComponent(PROFILE_HREF)}`)
  }, [loggedOut, router])

  if (me.error) return <p className="mt-8 text-[14px] text-[#c2410c]">{errorMessage(me.error)}</p>
  if (!user) return <p className="mt-8 text-[14px] text-muted">불러오는 중이에요.</p>
  if (!user.profile) return <p className="mt-8 text-[14px] text-muted">내 정보가 없어요.</p>
  return <Form email={user.email} profile={user.profile} />
}

function Form({ email, profile }: { email: string; profile: Profile }) {
  const router = useRouter()
  const [major, setMajor] = useState<string[]>([profile.department.id])
  const [admissionYear, setAdmissionYear] = useState<number | null>(profile.admissionYear)
  const [grade, setGrade] = useState<number | null>(profile.grade)
  const [isGraduate, setIsGraduate] = useState<boolean | null>(profile.isGraduate ?? null)
  const [doubleMajors, setDoubleMajors] = useState<string[]>(profile.doubleMajors.map((d) => d.id))
  const [minors, setMinors] = useState<string[]>(profile.minors.map((d) => d.id))
  const [serverError, setServerError] = useState<string | null>(null)
  const [save, { loading: saving }] = useMutation(UPDATE_PROFILE, {
    refetchQueries: ['Me'],
    awaitRefetchQueries: true,
  })

  const colleges = useQuery(COLLEGES)
  const collegeList = colleges.data?.colleges ?? []

  const departmentId = major[0]
  const budget = useQuery(
    MILEAGE_BUDGET,
    departmentId && admissionYear && grade ? { variables: { departmentId, admissionYear, grade } } : skipToken,
  )

  // 마일리지 총량: 처음엔 저장한 값. 학과, 학번, 학년 중 하나를 바꾸면 가입 화면처럼 수강편람 기준으로 다시 채운다
  const computed = budget.data?.mileageBudget?.budget ?? null
  const budgetKey = `${departmentId}-${admissionYear}-${grade}`
  const savedKey = `${profile.department.id}-${profile.admissionYear}-${profile.grade}`
  const [edited, setEdited] = useState<{ key: string; value: string } | null>({
    key: savedKey,
    value: String(profile.mileageBudget),
  })
  const budgetText = edited?.key === budgetKey ? edited.value : computed != null ? String(computed) : ''
  const budgetValue = BUDGET_TEXT.test(budgetText) ? Number(budgetText) : null
  const budgetEdited = edited?.key === budgetKey && computed != null && budgetValue !== computed

  const ready = departmentId && admissionYear && grade && budgetValue

  return (
    <form
      className="mt-8 flex flex-col gap-6"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        if (!ready || saving) return
        setServerError(null)
        save({
          variables: {
            input: {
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
          .then(() => router.push(MY_HREF))
          .catch((error) => setServerError(errorMessage(error)))
      }}
    >
      <div>
        <p className="text-[14px] font-semibold text-ink">이메일</p>
        <p className="mt-2 flex h-13 items-center rounded-[10px] border border-[#e5e9f0] bg-[#f6f8fb] px-4 text-[16px] text-muted">
          {email}
        </p>
      </div>

      {colleges.error ? (
        <p className="text-[14px] text-[#c2410c]">학과 목록을 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요.</p>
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

      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => router.push(MY_HREF)}
          className="h-13 flex-1 rounded-full border border-[#d9dfe8] text-[16px] text-ink hover:border-navy"
        >
          취소
        </button>
        <button
          type="submit"
          disabled={!ready || saving}
          className="h-13 flex-[2] rounded-full bg-navy text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a] disabled:cursor-not-allowed disabled:bg-[#c5cfdd]"
        >
          {saving ? '저장하는 중' : '저장하기'}
        </button>
      </div>

      {serverError && (
        <p role="alert" className="text-[14px] text-[#c2410c]">
          {serverError}
        </p>
      )}
    </form>
  )
}
