export const LOGIN_HREF = '/login'
// 시간표 만들기 첫 단계: 이번 학기 정보
export const SEMESTER_HREF = '/semester'
// 2단계: 과목 고르기
export const COURSES_HREF = '/courses'
// 3단계: 시간
export const TIMES_HREF = '/times'
// 4단계: 우선순위
export const PRIORITIES_HREF = '/priorities'
// 5단계: 시간표 후보
export const RESULTS_HREF = '/results'
// 5단계: 후보에서 고른 시간표 고치기
export const EDIT_HREF = '/timetable'
// 6단계: 마일리지 배분하기
export const MILEAGE_HREF = '/mileage'
// 시간표마다 따로 고치고 배분한다
export const editHref = (id: number) => `${EDIT_HREF}?id=${id}`
// 후보에서 고른, 아직 저장하지 않은 시간표 (내용은 sessionStorage, libs/newTimetable.ts)
export const NEW_TIMETABLE_HREF = `${EDIT_HREF}?new=1`
export const mileageHref = (id: number) => `${MILEAGE_HREF}?id=${id}`

/** 주소의 ?id= 를 시간표 번호로. 없거나 올바르지 않으면 null */
export function parseId(value: string | string[] | undefined): number | null {
  const n = Number(Array.isArray(value) ? value[0] : value)
  return Number.isInteger(n) && n > 0 ? n : null
}
// 마이 페이지: 내 정보와 저장한 시간표
export const MY_HREF = '/my'
// 마이 페이지에서 내 정보 (가입할 때 적은 것) 고치기
export const PROFILE_HREF = '/profile'
// 로그인이나 가입을 마친 뒤 갈 곳 (주소에 ?next= 가 없을 때)
export const AFTER_LOGIN_HREF = '/'

/** 로그인 뒤 돌아갈 주소. 이 사이트 안의 경로만 받는다 (다른 사이트로 보내는 주소는 버린다). */
export function safeNext(next: string | null): string {
  return next && next.startsWith('/') && !next.startsWith('//') ? next : AFTER_LOGIN_HREF
}
