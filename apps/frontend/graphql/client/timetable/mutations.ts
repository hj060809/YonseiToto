import { gql } from '@/__generated__'

export const PREPARE_TIMETABLE = gql(`
  mutation PrepareTimetable {
    prepareTimetable {
      ready
      problems
      notices
      summary
      request
      fake
      searchReason
      candidates {
        score
        credits
        penalties
        parts {
          name
          value
        }
        courses {
          courseCodeId
          division
          title
          credits
          building
          fakeTime
          source
          times {
            day
            period
          }
        }
      }
    }
  }
`)

export const SAVE_TIMETABLE_DRAFT = gql(`
  mutation SaveTimetableDraft(
    $sections: [DraftSectionInput!]!
    $candidate: Int
    $confirm: Boolean! = false
  ) {
    saveTimetableDraft(sections: $sections, candidate: $candidate, confirm: $confirm) {
      year
      term
      exists
      candidate
      confirmed
      credits
      maxCredits
      fake
      courses {
        courseCodeId
        division
        title
        credits
        building
        fakeTime
        source
        times {
          day
          period
        }
      }
    }
  }
`)
