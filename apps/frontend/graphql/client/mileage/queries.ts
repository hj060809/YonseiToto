import { gql } from '@/__generated__'

export const MILEAGE_PLAN = gql(`
  query MileagePlan($timetableId: Int!) {
    mileagePlan(timetableId: $timetableId) {
      budget
      maxPerCourse
      semester
      standardUsed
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
        record
        basedOn
        times {
          day
          period
          kind
        }
      }
    }
  }
`)
