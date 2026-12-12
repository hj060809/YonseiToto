import { gql } from '@/__generated__'

// purpose: sign_up(가입), log_in(로그인). 메일로 6자리 코드를 보낸다
export const REQUEST_EMAIL_CODE = gql(`
  mutation RequestEmailCode($emailId: String!, $purpose: String!) {
    requestEmailCode(emailId: $emailId, purpose: $purpose)
  }
`)

export const SIGN_UP = gql(`
  mutation SignUp($input: SignUpInput!, $code: String!) {
    signUp(input: $input, code: $code) {
      email
    }
  }
`)

// 내 정보 (이메일 말고 가입할 때 적은 것) 를 고친다
export const UPDATE_PROFILE = gql(`
  mutation UpdateProfile($input: ProfileInputType!) {
    updateProfile(input: $input) {
      email
    }
  }
`)

export const LOG_IN = gql(`
  mutation LogIn($emailId: String!, $code: String) {
    logIn(emailId: $emailId, code: $code) {
      email
    }
  }
`)

export const LOG_OUT = gql(`
  mutation LogOut {
    logOut
  }
`)

// 계정과 그 계정의 모든 기록을 지운다. emailId 는 확인용으로 다시 적은 이메일 아이디
export const DELETE_ACCOUNT = gql(`
  mutation DeleteAccount($emailId: String!) {
    deleteAccount(emailId: $emailId)
  }
`)
