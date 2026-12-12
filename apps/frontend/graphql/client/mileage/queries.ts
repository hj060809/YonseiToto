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

export const MILEAGE_HISTORY = gql(`
  query MileageHistory($courseCodeId: Int!, $division: Int!) {
    mileageHistory(courseCodeId: $courseCodeId, division: $division) {
      semester
      practiceDivision
      professors
      capacity
      maxMileage
      majorQuota
      bids {
        mileage
        grade
        isInMajor
        requested
        isGraduate
        isFirst
        isRegistered
        creditCompletionRate
        earnedBefPerAllowed
      }
    }
  }
`)
