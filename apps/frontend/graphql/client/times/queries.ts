import { gql } from '@/__generated__'

export const TIME_PLAN = gql(`
  query TimePlan {
    timePlan {
      year
      term
      hasStatus
      fromPrevious
      slots {
        day
        period
        kind
      }
      freeDays
      keepMealTime
      maxClassesPerDay
      maxConsecutive
    }
  }
`)
