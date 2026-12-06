import { gql } from '@/__generated__'

export const PREPARE_TIMETABLE = gql(`
  mutation PrepareTimetable {
    prepareTimetable {
      ready
      problems
      notices
      summary
      request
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
          code
          practiceDivision
          professors
          rooms
          source
          times {
            day
            period
            kind
          }
        }
      }
    }
  }
`)

export const CREATE_TIMETABLE_DRAFT = gql(`
  mutation CreateTimetableDraft($sections: [DraftSectionInput!]!, $candidate: Int, $confirm: Boolean! = false) {
    createTimetableDraft(sections: $sections, candidate: $candidate, confirm: $confirm) {
      id
      name
      year
      term
      candidate
      confirmed
      credits
      maxCredits
      updatedAt
      courses {
        courseCodeId
        division
        title
        credits
        building
        code
        practiceDivision
        professors
        rooms
        source
        times {
          day
          period
          kind
        }
      }
    }
  }
`)

export const SAVE_TIMETABLE_DRAFT = gql(`
  mutation SaveTimetableDraft($id: Int!, $sections: [DraftSectionInput!]!, $confirm: Boolean! = false) {
    saveTimetableDraft(id: $id, sections: $sections, confirm: $confirm) {
      id
      name
      year
      term
      candidate
      confirmed
      credits
      maxCredits
      updatedAt
      courses {
        courseCodeId
        division
        title
        credits
        building
        code
        practiceDivision
        professors
        rooms
        source
        times {
          day
          period
          kind
        }
      }
    }
  }
`)

export const RENAME_TIMETABLE_DRAFT = gql(`
  mutation RenameTimetableDraft($id: Int!, $name: String!) {
    renameTimetableDraft(id: $id, name: $name) {
      id
      name
    }
  }
`)

export const DELETE_TIMETABLE_DRAFT = gql(`
  mutation DeleteTimetableDraft($id: Int!) {
    deleteTimetableDraft(id: $id)
  }
`)
