import { gql } from '@/__generated__'

export const CURRENT_SEMESTER = gql(`
  query CurrentSemester {
    currentSemester {
      year
      term
      graduationCredits
      graduationReason
      status {
        earnedCredits
        prevEarnedCredits
        prevAllowedCredits
        maxCredits
      }
    }
  }
`)
