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
