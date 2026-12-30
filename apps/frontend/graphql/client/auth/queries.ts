import { gql } from '@/__generated__'

export const ME = gql(`
  query Me {
    me {
      email
      profile {
        department {
          id
          name
        }
        admissionYear
        grade
        isGraduate
        mileageBudget
        doubleMajors {
          id
        }
        minors {
          id
        }
      }
    }
  }
`)

/** 방금 보낸 인증 코드 메일이 '없는 주소' 로 되돌아왔는가. 서버가 보낸 뒤 최대 20초 기다렸다가 답한다 */
export const EMAIL_CODE_BOUNCED = gql(`
  query EmailCodeBounced($emailId: String!) {
    emailCodeBounced(emailId: $emailId)
  }
`)
