// 인증(Supabase Auth)을 붙이기 전까지는 항상 비로그인 상태로 본다.
// 붙인 뒤에는 로그인 상태면 시간표 만들기 첫 단계로 보낸다.
export const LOGIN_HREF = '/login'
export const START_HREF = LOGIN_HREF
