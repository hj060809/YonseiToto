/**
 * 후보에서 고른 새 시간표. 편집 화면을 나갈 때 내 시간표로 저장하므로,
 * 그 전까지는 이 탭의 sessionStorage 에만 둔다 (새로 고쳐도 남는다).
 */
import { print } from 'graphql'
import type { DraftSectionInput } from '@/__generated__/graphql'
import { CREATE_TIMETABLE_DRAFT } from '@/graphql/client/timetable/mutations'
import { GRAPHQL_ENDPOINT } from '@/libs/apolloClient'

const KEY = 'yonpick:new-timetable'

export type NewTimetable = { candidate: number | null; sections: DraftSectionInput[] }

export function writeNewTimetable(value: NewTimetable) {
  sessionStorage.setItem(KEY, JSON.stringify(value))
}

export function readNewTimetable(): NewTimetable | null {
  try {
    const raw = sessionStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as NewTimetable) : null
  } catch {
    return null
  }
}

export function clearNewTimetable() {
  sessionStorage.removeItem(KEY)
}

/**
 * 탭을 닫거나 새로 고칠 때 저장한다. 페이지가 사라져도 요청이 끝까지 가도록 keepalive 로 보낸다.
 * 응답은 볼 수 없으므로 실패해도 알 수 없다.
 */
export function saveNewTimetableOnExit(value: NewTimetable) {
  fetch(GRAPHQL_ENDPOINT, {
    method: 'POST',
    keepalive: true,
    credentials: 'include',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({
      query: print(CREATE_TIMETABLE_DRAFT),
      variables: { sections: value.sections, candidate: value.candidate },
    }),
  }).catch(() => {})
}
