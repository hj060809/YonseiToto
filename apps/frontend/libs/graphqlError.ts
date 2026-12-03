import { CombinedGraphQLErrors } from '@apollo/client'

/** 화면에 보여 줄 오류 문장. 서버가 보낸 문장이 있으면 그것을, 없으면 연결 오류 문장을 쓴다. */
export function errorMessage(error: unknown): string {
  if (CombinedGraphQLErrors.is(error) && error.errors[0]?.message) return error.errors[0].message
  return '서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.'
}
