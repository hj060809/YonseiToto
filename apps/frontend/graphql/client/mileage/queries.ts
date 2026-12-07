import { gql } from '@/__generated__'

export const MILEAGE_PLAN = gql(`
  query MileagePlan($timetableId: Int!) {
    mileagePlan(timetableId: $timetableId) {
      budget
      maxPerCourse
      standardUsed
      missing
      courses {
        courseCodeId
        division
        practiceDivision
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
          kind
        }
      }
    }
  }
`)
