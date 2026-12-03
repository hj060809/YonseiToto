import { gql } from '@/__generated__'

export const SIGN_UP = gql(`
  mutation SignUp($input: SignUpInput!) {
    signUp(input: $input) {
      email
    }
  }
`)

export const LOG_IN = gql(`
  mutation LogIn($emailId: String!) {
    logIn(emailId: $emailId) {
      email
    }
  }
`)

export const LOG_OUT = gql(`
  mutation LogOut {
    logOut
  }
`)
