import { gql } from '@/__generated__'

export const MILEAGE_PLAN = gql(`
  query MileagePlan {
    mileagePlan {
      budget
      maxPerCourse
      standardUsed
      missing
      courses {
        courseCodeId
        division
        title
        credits
        source
        cap
        weight
        isInMajor
        isFirst
        recommended
        curve
        saved
        times {
          day
          period
        }
      }
    }
  }
`)
