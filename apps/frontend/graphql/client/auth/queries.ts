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
